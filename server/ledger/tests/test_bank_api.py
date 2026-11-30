"""The bank's two read endpoints (L7-15): an association's bank accounts,
and one bank account against the books for one month.
"""

import datetime
import re
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import ROLES, World, table_counts
from conftest import ApiClient, TwoCompanies
from ledger import api as ledger_api
from ledger.api import (
    MAX_SAFE_CENTS,
    FigureTooLarge,
    ReconciliationView,
    StoredReconciliation,
    build_reconciliation,
)
from ledger.bank import Figures, Unaccounted
from ledger.models import BankReconciliation
from ledger.tests.actors import system_actor
from ledger.tests.banking import (
    import_statement,
    line_ids,
    match_statement,
    open_account,
    reconcile,
    reconcile_february,
    reconcile_january,
    record_item,
    two_months,
)
from ledger.tests.books import new_association, new_books
from ledger.tests.closing import close
from ledger.tests.documents import pay
from tenancy.context import set_company
from tenancy.models import Association

MISSING = UUID("01960000-0000-7000-8000-00000000dead")
NOT_FOUND = {"detail": "not found"}
ISO_UTC = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z")


def _accounts_url(association_id: UUID) -> str:
    return f"/api/associations/{association_id}/bank-accounts"


def _url(bank_account_id: UUID) -> str:
    return f"/api/bank-accounts/{bank_account_id}/reconciliation"


def _reconciliation(
    client: ApiClient, bank_account_id: UUID, period: str
) -> dict[str, Any]:
    response = client.get(_url(bank_account_id), {"period": period})
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == {
        "bank_account",
        "association",
        "period",
        "statement",
        "ledger_balance_cents",
        "deposits_in_transit",
        "outstanding_payments",
        "difference_cents",
        "reconciliation",
        "review",
    }
    return body


def _period(label: str, last: int, status: str = "open") -> dict[str, Any]:
    return {
        "label": label,
        "first_day": f"{label}-01",
        "last_day": f"{label}-{last}",
        "status": status,
        "closed_at": None,
    }


# --- The bank accounts --------------------------------------------------------


@pytest.mark.django_db
def test_bank_accounts_are_listed_in_account_code_order(world: World) -> None:
    """The endpoint lists an association's bank accounts in the order of
    their cash accounts' codes, each with its name, the day it opened, its
    cash account and that account's fund. A ledger with no bank account
    answers an empty list."""
    books = new_books(world.admin, operating=100_000, reserve=200_000)
    client = world.client("read_only")
    response = client.get(_accounts_url(books.association_id))
    assert response.status_code == 200
    assert response.json() == {"items": []}

    # Opened in the other order.
    reserve = open_account(world.admin, books, "reserve_cash", 200_000)
    operating = open_account(world.admin, books, "operating_cash", 100_000)

    response = client.get(_accounts_url(books.association_id))
    assert response.status_code == 200, response.content
    assert response.json() == {
        "items": [
            {
                "id": str(operating),
                "name": "Bank account behind operating_cash",
                "opened_on": "2025-01-01",
                "account": {"code": "1000", "name": "Operating cash"},
                "fund": {"code": "operating", "name": "Operating fund"},
            },
            {
                "id": str(reserve),
                "name": "Bank account behind reserve_cash",
                "opened_on": "2025-01-01",
                "account": {"code": "1500", "name": "Reserve cash"},
                "fund": {"code": "reserve", "name": "Reserve fund"},
            },
        ]
    }


# --- The reconciliation: the figures of L7-9 ----------------------------------


@pytest.mark.django_db
def test_reconciliation_shows_the_figures_of_both_months(world: World) -> None:
    """The reconciliation endpoint returns the spec's shape with the figures
    of L7-9 for its two months: the statement and whether each line is
    matched, the books' balance, what is in transit and outstanding line by
    line, a difference of zero, and who reconciled it and when."""
    months = two_months(world)
    books, account = months.books, months.bank_account_id
    client = world.client("read_only")
    names = {
        "bank_account": {
            "id": str(account),
            "name": "Bank account behind operating_cash",
        },
        "association": {
            "id": str(books.association_id),
            "name": Association.objects.get(pk=books.association_id).name,
        },
    }

    # Before anything is matched: every cash line but the opening entry's
    # is in transit or outstanding, the fee is not in the books, and the
    # statement is 16,000 above what rule 9 gives.
    body = _reconciliation(client, account, "2025-01")
    assert body == {
        **names,
        "period": _period("2025-01", 31),
        "statement": {
            "opening_balance_cents": 100_000,
            "closing_balance_cents": 116_000,
            "lines": [
                {
                    "line_no": 1,
                    "posted_date": "2025-01-11",
                    "kind": "deposit",
                    "direction": "in",
                    "amount_cents": 30_000,
                    "reference": "DEP-check-2025-01-10",
                    "description": "deposit DEP-check-2025-01-10",
                    "matched": False,
                },
                {
                    "line_no": 2,
                    "posted_date": "2025-01-24",
                    "kind": "check",
                    "direction": "out",
                    "amount_cents": 12_500,
                    "reference": "1001",
                    "description": "check 1001",
                    "matched": False,
                },
                {
                    "line_no": 3,
                    "posted_date": "2025-01-31",
                    "kind": "fee",
                    "direction": "out",
                    "amount_cents": 1_500,
                    "reference": "FEE-2025-01",
                    "description": "fee FEE-2025-01",
                    "matched": False,
                },
            ],
        },
        "ledger_balance_cents": 130_500,
        "deposits_in_transit": {
            "total_cents": 50_000,
            "items": [
                {
                    "entry_date": "2025-01-10",
                    "memo": "Payment received",
                    "amount_cents": 30_000,
                },
                {
                    "entry_date": "2025-01-31",
                    "memo": "Payment received",
                    "amount_cents": 20_000,
                },
            ],
        },
        "outstanding_payments": {
            "total_cents": 19_500,
            "items": [
                {
                    "entry_date": "2025-01-20",
                    "memo": body["outstanding_payments"]["items"][0]["memo"],
                    "amount_cents": 12_500,
                },
                {
                    "entry_date": "2025-01-30",
                    "memo": body["outstanding_payments"]["items"][1]["memo"],
                    "amount_cents": 7_000,
                },
            ],
        },
        # 116,000 less (130,500 - 50,000 + 19,500).
        "difference_cents": 16_000,
        "reconciliation": None,
        "review": None,
    }
    assert all(
        item["memo"].startswith("Payment of invoice INV-")
        for item in body["outstanding_payments"]["items"]
    )

    # Reconciled: the figures of L7-9 for January.
    reconcile_january(world.actors["accountant"], months)
    january = _reconciliation(client, account, "2025-01")
    assert [line["matched"] for line in january["statement"]["lines"]] == [True] * 3
    assert (
        january["statement"]["closing_balance_cents"],
        january["ledger_balance_cents"],
        january["deposits_in_transit"],
        january["outstanding_payments"]["total_cents"],
        [item["amount_cents"] for item in january["outstanding_payments"]["items"]],
        january["difference_cents"],
    ) == (
        116_000,
        129_000,
        {
            "total_cents": 20_000,
            "items": [
                {
                    "entry_date": "2025-01-31",
                    "memo": "Payment received",
                    "amount_cents": 20_000,
                }
            ],
        },
        7_000,
        [7_000],
        0,
    )
    stored = january["reconciliation"]
    assert set(stored) == {"reconciled_at", "by", "current"}
    assert ISO_UTC.fullmatch(stored["reconciled_at"])
    row = BankReconciliation.objects.get(statement_id=months.january)
    assert stored["reconciled_at"] == row.created_at.astimezone(datetime.UTC).strftime(
        "%Y-%m-%dT%H:%M:%S.%fZ"
    )
    assert (stored["by"], stored["current"]) == (
        {
            "type": "staff",
            "id": str(world.staff_ids["accountant"]),
            "email": world.emails["accountant"],
        },
        True,
    )

    # February has no statement yet: the books' side is still shown, and
    # there is no difference to state.
    february = _reconciliation(client, account, "2025-02")
    assert (
        february["period"],
        february["statement"],
        february["ledger_balance_cents"],
        february["deposits_in_transit"]["total_cents"],
        february["outstanding_payments"]["total_cents"],
        february["difference_cents"],
        february["reconciliation"],
    ) == (_period("2025-02", 28), None, 129_000, 20_000, 7_000, None, None)

    # February's statement, reconciled by the system actor: nothing in
    # transit, nothing outstanding, and no email for an actor with none.
    set_company(world.company.id)
    reconcile_february(system_actor(world.company.id), months)
    february = _reconciliation(client, account, "2025-02")
    assert {
        key: february[key]
        for key in february
        if key not in ("reconciliation", "review")
    } == {
        **names,
        "period": _period("2025-02", 28),
        "statement": {
            "opening_balance_cents": 116_000,
            "closing_balance_cents": 129_000,
            "lines": [
                {
                    "line_no": 1,
                    "posted_date": "2025-02-02",
                    "kind": "deposit",
                    "direction": "in",
                    "amount_cents": 20_000,
                    "reference": "DEP-ach-2025-01-31",
                    "description": "deposit DEP-ach-2025-01-31",
                    "matched": True,
                },
                {
                    "line_no": 2,
                    "posted_date": "2025-02-05",
                    "kind": "check",
                    "direction": "out",
                    "amount_cents": 7_000,
                    "reference": "1002",
                    "description": "check 1002",
                    "matched": True,
                },
            ],
        },
        "ledger_balance_cents": 129_000,
        "deposits_in_transit": {"total_cents": 0, "items": []},
        "outstanding_payments": {"total_cents": 0, "items": []},
        "difference_cents": 0,
    }
    assert (
        february["reconciliation"]["by"],
        february["reconciliation"]["current"],
    ) == ({"type": "system", "id": None, "email": None}, True)
    # Who checked: February's reconciliation, the system as the one who
    # made it, and no review.
    assert february["review"] == {
        "reconciliation_id": str(
            BankReconciliation.objects.values_list("id", flat=True).get(
                statement__bank_account_id=account,
                statement__period__first_day=datetime.date(2025, 2, 1),
            )
        ),
        "reconciled_by": {"type": "system", "id": None, "label": None},
        "reviewed_at": None,
        "reviewed_by": None,
        "reviewer_payments": None,
    }
    # January is as it was: what reached the bank in February was still in
    # transit and outstanding at the end of January.
    again = _reconciliation(client, account, "2025-01")
    assert again == january

    # After the close the period says so.
    close(world.admin, books.association_id, "2025-01")
    closed = _reconciliation(client, account, "2025-01")
    assert closed["period"]["status"] == "closed"
    assert ISO_UTC.fullmatch(closed["period"]["closed_at"])
    assert {**closed, "period": january["period"]} == january


@pytest.mark.django_db
def test_reconciliation_says_when_it_is_no_longer_current(world: World) -> None:
    """`current` is false for the stale reconciliation of L7-11, whose
    difference is still zero, and true after the statement is reconciled
    again. An unmatched line and a month that does not agree show a
    difference that is not zero, signed."""
    months = two_months(world)
    account = months.bank_account_id
    client = world.client("manager")
    reconcile_january(world.admin, months)
    assert _reconciliation(client, account, "2025-01")["reconciliation"]["current"]

    # A late entry: 5,000 more received on January 28.
    pay(world.admin, months.unit_id, "2025-01-28", 5_000)
    stale = _reconciliation(client, account, "2025-01")
    assert (
        stale["ledger_balance_cents"],
        stale["deposits_in_transit"]["total_cents"],
        stale["outstanding_payments"]["total_cents"],
        stale["difference_cents"],
        stale["reconciliation"]["current"],
    ) == (134_000, 25_000, 7_000, 0, False)
    first = stale["reconciliation"]["reconciled_at"]

    reconcile(world.admin, months.january)
    again = _reconciliation(client, account, "2025-01")
    assert (again["difference_cents"], again["reconciliation"]["current"]) == (0, True)
    # The latest reconciliation is the one shown.
    assert again["reconciliation"]["reconciled_at"] > first
    assert again["reconciliation"]["by"]["email"] == world.emails["admin"]

    # A statement that shows less than the books: 400 below, and above when
    # the books hold a payment the bank has not seen as such.
    other = new_books(world.admin, operating=1_000)
    opened = open_account(world.admin, other, "operating_cash", 1_000)
    statement = import_statement(
        world.admin,
        opened,
        "2025-01",
        1_000,
        [
            ("2025-01-31", "fee", 400, "FEE-2025-01"),
            ("2025-01-31", "deposit", 250, "Counter deposit"),
        ],
    )
    body = _reconciliation(client, opened, "2025-01")
    # 850 at the bank against 1,000 in the books.
    assert (body["ledger_balance_cents"], body["difference_cents"]) == (1_000, -150)
    assert match_statement(world.admin, statement) == {"matched": 0, "unmatched": 2}
    record_item(world.admin, line_ids(statement)[0])
    body = _reconciliation(client, opened, "2025-01")
    assert (body["ledger_balance_cents"], body["difference_cents"]) == (600, 250)
    assert [line["matched"] for line in body["statement"]["lines"]] == [True, False]
    assert body["reconciliation"] is None


# --- The limit of an exact figure ---------------------------------------------


def _view(
    closing_cents: int,
    ledger_cents: int,
    in_transit: int = 0,
    outstanding: int = 0,
    stored: tuple[int, int, int, int] | None = None,
) -> ReconciliationView:
    """What the response is built from, for a statement that closes with
    `closing_cents` and books of `ledger_cents`, with one line in transit
    and one outstanding where an amount is given."""

    def item(cents: int) -> tuple[Unaccounted, ...]:
        if not cents:
            return ()
        day = datetime.date(2025, 1, 31)
        return (Unaccounted(MISSING, MISSING, "general", day, "Line", cents),)

    return ReconciliationView(
        bank_account_id=MISSING,
        bank_account_name="Operating account",
        association_id=MISSING,
        association_name="Abbott Townhomes",
        first_day=datetime.date(2025, 1, 1),
        last_day=datetime.date(2025, 1, 31),
        status="open",
        closed_at=None,
        statement=(0, closing_cents),
        lines=[],
        books=Figures(ledger_cents, item(in_transit), item(outstanding)),
        reconciliation=(
            None
            if stored is None
            else StoredReconciliation(
                datetime.datetime(2026, 12, 1, tzinfo=datetime.UTC),
                "system",
                None,
                None,
                stored,
            )
        ),
    )


def test_the_reconciliation_builder_accepts_the_largest_exact_figure() -> None:
    """A figure of exactly 9,007,199,254,740,991 cents is answered, as a
    balance, as a total and as a difference; and a difference of exactly
    minus that."""
    assert MAX_SAFE_CENTS == 9007199254740991 == 2**53 - 1
    largest = 9007199254740991
    balanced = build_reconciliation(_view(largest, largest))
    assert (
        balanced["statement"]["closing_balance_cents"],
        balanced["ledger_balance_cents"],
        balanced["difference_cents"],
    ) == (largest, largest, 0)
    # The statement that much above what the books give, and that much
    # below.
    above = build_reconciliation(_view(largest, 0))
    assert above["difference_cents"] == largest
    below = build_reconciliation(_view(0, largest))
    assert below["difference_cents"] == -largest
    assert below["ledger_balance_cents"] == largest
    # As a total in transit and as a total outstanding.
    in_transit = build_reconciliation(_view(0, largest, in_transit=largest))
    assert in_transit["deposits_in_transit"]["total_cents"] == largest
    assert in_transit["difference_cents"] == 0
    outstanding = build_reconciliation(_view(largest, 0, outstanding=largest))
    assert outstanding["outstanding_payments"] == {
        "total_cents": largest,
        "items": [
            {
                "entry_date": datetime.date(2025, 1, 31),
                "memo": "Line",
                "amount_cents": largest,
            }
        ],
    }
    # The figures stored with a reconciliation are compared, not sent.
    stale = build_reconciliation(
        _view(100, 100, stored=(100, largest + 5, largest + 5, 0))
    )
    assert stale["reconciliation"]["current"] is False
    current = build_reconciliation(_view(100, 100, stored=(100, 100, 0, 0)))
    assert current["reconciliation"]["current"] is True


@pytest.mark.parametrize(
    "view",
    [
        # One more, in a balance, in a total, and in the difference in
        # either direction.
        _view(9007199254740992, 9007199254740992),
        _view(0, 0, in_transit=9007199254740992, outstanding=9007199254740992),
        _view(9007199254740992, 0),
        _view(0, 9007199254740992),
        # Every figure fits and the difference does not: 9,007,199,254,740,991
        # at the bank against one cent below zero in the books, and the
        # other way round.
        _view(9007199254740991, -1),
        _view(0, 9007199254740991, outstanding=1),
        _view(1, -9007199254740991),
    ],
)
def test_the_reconciliation_builder_refuses_a_larger_figure(
    view: ReconciliationView,
) -> None:
    """A figure of 9,007,199,254,740,992 cents, in a balance, in a total or
    in the difference in either direction, is refused."""
    with pytest.raises(FigureTooLarge):
        build_reconciliation(view)


@pytest.mark.django_db
def test_reconciliation_answers_500_for_a_figure_too_large(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The endpoint refuses to answer with a figure a browser would not read
    exactly: 500 `{"detail": "figure too large"}`. The absolute value is
    taken, because the difference is signed."""
    months = two_months(world)
    client = world.client("admin")
    for ledger_cents in (9007199254740992 + 116_000, -9007199254740992 + 116_000):
        monkeypatch.setattr(
            ledger_api,
            "figures",
            lambda association_id, cash_account_id, last_day, cents=ledger_cents: (
                Figures(cents, (), ())
            ),
        )
        response = client.get(_url(months.bank_account_id), {"period": "2025-01"})
        assert response.status_code == 500, ledger_cents
        assert response.json() == {"detail": "figure too large"}
    # One cent nearer, the difference is exactly the largest figure.
    monkeypatch.setattr(
        ledger_api,
        "figures",
        lambda association_id, cash_account_id, last_day: Figures(
            116_000 - 9007199254740991, (), ()
        ),
    )
    response = client.get(_url(months.bank_account_id), {"period": "2025-01"})
    assert response.status_code == 200, response.content
    assert response.json()["difference_cents"] == 9007199254740991


# --- Who may read, and what is not found ---------------------------------------


@pytest.mark.django_db
def test_bank_endpoints_need_a_session_and_rows_of_the_company(
    world: World, two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """Both endpoints answer 401 without a session, 404 for another
    company's rows, for rows that do not exist and for a month with no
    period, and 422 for a `period` that is not a `Month`. All four roles
    can read both."""
    a, b = world.company, two_companies.b
    association_id, account = a.association_ids[1], a.bank_account_id
    for url, query in (
        (_accounts_url(association_id), {}),
        (_url(account), {"period": "2025-01"}),
    ):
        response = api_client.get(url, query)
        assert response.status_code == 401
        assert response.json() == {"detail": "Unauthorized"}

    # The fixture's second association: a bank account behind reserve cash,
    # whose January statement shows 300 of interest and is reconciled.
    for role in ROLES:
        client = world.client(role)
        listed = client.get(_accounts_url(association_id))
        assert listed.status_code == 200, role
        assert [item["id"] for item in listed.json()["items"]] == [str(account)]
        body = _reconciliation(client, account, "2025-01")
        assert (
            body["statement"]["closing_balance_cents"],
            body["ledger_balance_cents"],
            body["difference_cents"],
            body["reconciliation"]["current"],
            body["period"]["status"],
        ) == (300, 300, 0, True, "closed")

    client = world.client("read_only")
    no_ledger = new_association(world.admin)
    # Company B's second association has a bank account of its own.
    for other in (b.association_ids[1], no_ledger, MISSING):
        response = client.get(_accounts_url(other))
        assert response.status_code == 404, other
        assert response.json() == NOT_FOUND
    for other_account in (b.bank_account_id, MISSING):
        response = client.get(_url(other_account), {"period": "2025-01"})
        assert response.status_code == 404, other_account
        assert response.json() == NOT_FOUND
    # A month the ledger has no period for.
    for period in ("2024-12", "2026-01", "2099-12"):
        response = client.get(_url(account), {"period": period})
        assert response.status_code == 404, period
        assert response.json() == NOT_FOUND

    # A `period` that is not a Month, or is missing.
    for period in ("2025-1", "2025-13", "1999-12", "January", "2025-01-31", ""):
        response = client.get(_url(account), {"period": period})
        assert response.status_code == 422, period
    assert client.get(_url(account)).status_code == 422
    assert client.get("/api/bank-accounts/not-an-id/reconciliation").status_code == 422
    assert client.get("/api/associations/not-an-id/bank-accounts").status_code == 422


@pytest.mark.django_db
def test_the_bank_endpoints_change_nothing(world: World) -> None:
    """Reading the bank accounts and a reconciliation writes no row, reads
    the three figures of the books with one statement, and the endpoints
    accept no POST."""
    months = two_months(world)
    reconcile_january(world.admin, months)
    client = world.client("admin")
    set_company(world.company.id)
    counts = table_counts()
    with CaptureQueriesContext(connection) as captured:
        client.get(_accounts_url(months.books.association_id))
        _reconciliation(client, months.bank_account_id, "2025-01")
    statements = [query["sql"] for query in captured.captured_queries]
    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    written = [sql for sql in statements if sql.lstrip().upper().startswith(changing)]
    # The session is the only thing a read may touch.
    assert all("django_session" in sql for sql in written), written
    # One statement reads the cash account's lines: the balance, what is in
    # transit and what is outstanding are one moment of the journal.
    assert len([sql for sql in statements if "journal_line" in sql]) == 1
    set_company(world.company.id)
    assert table_counts() == counts
    assert (
        client.post(_accounts_url(months.books.association_id), {}).status_code == 405
    )
    assert client.post(_url(months.bank_account_id), {}).status_code == 405
