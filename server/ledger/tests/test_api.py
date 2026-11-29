"""The ledger's read endpoints (L4-7, L4-7a, L4-7b, L4-8): an association's
periods, and its trial balance by fund for one month.
"""

import datetime
import re
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import ROLES, World
from conftest import ApiClient, TwoCompanies
from ledger import api as ledger_api
from ledger.api import (
    MAX_SAFE_CENTS,
    FigureTooLarge,
    TrialBalanceRow,
    build_trial_balance,
)
from ledger.models import Period, PeriodBalance
from ledger.tests.books import Books, new_association, new_books
from ledger.tests.closing import (
    Figures,
    close,
    january_books,
)
from ledger.tests.documents import bill, invoice, pay
from tenancy.models import Association

# The chart in the order the trial balance lists it: (fund, code, name,
# type), written out by hand from the table in docs/specs/m1-ledger.md and
# the two accounts of docs/specs/m1-7-bank-reconciliation.md.
CHART = [
    ("operating", "1000", "Operating cash", "asset"),
    ("operating", "1200", "Assessments receivable", "asset"),
    ("operating", "2000", "Accounts payable", "liability"),
    ("operating", "2100", "Prepaid assessments", "liability"),
    ("operating", "2900", "Due to (from) reserve fund", "liability"),
    ("operating", "3000", "Operating fund balance", "equity"),
    ("operating", "4000", "Assessments", "revenue"),
    ("operating", "6100", "Landscaping", "expense"),
    ("operating", "6110", "Pool", "expense"),
    ("operating", "6120", "Janitorial", "expense"),
    ("operating", "6130", "Pest control", "expense"),
    ("operating", "6200", "Plumbing", "expense"),
    ("operating", "6210", "Electrical", "expense"),
    ("operating", "6220", "Heating and cooling", "expense"),
    ("operating", "6230", "General repairs", "expense"),
    ("operating", "6240", "Tree service", "expense"),
    ("operating", "6300", "Bank fees", "expense"),
    ("reserve", "1500", "Reserve cash", "asset"),
    ("reserve", "1900", "Due from (to) operating fund", "asset"),
    ("reserve", "2500", "Accounts payable, reserve", "liability"),
    ("reserve", "3500", "Replacement fund balance", "equity"),
    ("reserve", "4500", "Reserve assessments", "revenue"),
    ("reserve", "4600", "Interest income", "revenue"),
    ("reserve", "7100", "Roofing", "expense"),
    ("reserve", "7200", "Painting", "expense"),
    ("reserve", "7300", "Paving", "expense"),
]
FIGURE_FIELDS = (
    "opening_debit_cents",
    "opening_credit_cents",
    "debit_cents",
    "credit_cents",
    "closing_debit_cents",
    "closing_credit_cents",
)
TOTAL_FIELDS = FIGURE_FIELDS[2:]
ISO_UTC = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z")


def _periods_url(association_id: UUID) -> str:
    return f"/api/associations/{association_id}/periods"


def _trial_balance_url(association_id: UUID) -> str:
    return f"/api/associations/{association_id}/trial-balance"


def _trial_balance(client: ApiClient, association_id: UUID, period: str) -> Any:
    response = client.get(_trial_balance_url(association_id), {"period": period})
    assert response.status_code == 200, response.content
    return response.json()


def _by_code(body: dict[str, Any]) -> dict[str, tuple[int, ...]]:
    """Every account's six figures, by account code."""
    return {
        account["code"]: tuple(account[field] for field in FIGURE_FIELDS)
        for fund in body["funds"]
        for account in fund["accounts"]
    }


def _signed(body: dict[str, Any]) -> dict[str, Figures]:
    """Every account's figures as a close stores them, by account code:
    (opening, debits, credits, closing), with a credit balance negative."""
    return {
        code: (
            opening_debit - opening_credit,
            debits,
            credits,
            closing_debit - closing_credit,
        )
        for code, (
            opening_debit,
            opening_credit,
            debits,
            credits,
            closing_debit,
            closing_credit,
        ) in _by_code(body).items()
    }


def _stored(period_id: UUID) -> dict[str, Figures]:
    """The balances a close stored for a period, by account code."""
    return {
        code: (opening, debits, credits, closing)
        for code, opening, debits, credits, closing in PeriodBalance.objects.filter(
            period_id=period_id
        ).values_list(
            "account__code",
            "opening_cents",
            "debit_cents",
            "credit_cents",
            "closing_cents",
        )
    }


def _assert_well_formed(body: dict[str, Any]) -> None:
    """What L4-7 asks of every trial balance: both funds and all 26 accounts
    in code order, each balance in exactly one of its debit and credit
    fields, and fund totals and grand totals that are the sums of the rows."""
    assert set(body) == {
        "association",
        "period",
        "funds",
        "closing_debit_cents",
        "closing_credit_cents",
    }
    assert [(fund["code"], fund["name"]) for fund in body["funds"]] == [
        ("operating", "Operating fund"),
        ("reserve", "Reserve fund"),
    ]
    listed = [
        (fund["code"], account["code"], account["name"], account["type"])
        for fund in body["funds"]
        for account in fund["accounts"]
    ]
    assert listed == CHART
    assert [len(fund["accounts"]) for fund in body["funds"]] == [17, 9]
    for fund in body["funds"]:
        assert set(fund) == {"code", "name", "accounts", "groups", *TOTAL_FIELDS}
        for account in fund["accounts"]:
            assert set(account) == {"code", "name", "type", *FIGURE_FIELDS}
            for field in FIGURE_FIELDS:
                assert type(account[field]) is int and account[field] >= 0
            # A balance is in exactly one of its two fields; the other is 0.
            assert 0 in (
                account["opening_debit_cents"],
                account["opening_credit_cents"],
            )
            assert 0 in (
                account["closing_debit_cents"],
                account["closing_credit_cents"],
            )
            assert (
                account["opening_debit_cents"]
                - account["opening_credit_cents"]
                + account["debit_cents"]
                - account["credit_cents"]
                == account["closing_debit_cents"] - account["closing_credit_cents"]
            )
        for field in TOTAL_FIELDS:
            assert fund[field] == sum(a[field] for a in fund["accounts"]), field
        # Each fund balances on its own.
        assert fund["closing_debit_cents"] == fund["closing_credit_cents"]
        assert fund["debit_cents"] - fund["credit_cents"] == sum(
            a["opening_credit_cents"] - a["opening_debit_cents"]
            for a in fund["accounts"]
        )
    for field in ("closing_debit_cents", "closing_credit_cents"):
        assert body[field] == sum(fund[field] for fund in body["funds"])


# --- L4-7: the trial balance ---------------------------------------------------


@pytest.mark.django_db
def test_trial_balance_lists_both_funds_and_every_account(world: World) -> None:
    """The trial balance lists both funds and all 26 accounts in code order,
    each balance in exactly one of its debit and credit fields, with fund
    totals and grand totals that are the sums of the rows. For a closed
    period every account's figures equal its `period_balance` row."""
    books, _ = january_books(world)
    association_id = books.association_id
    client = world.client("read_only")

    body = _trial_balance(client, association_id, "2025-01")

    _assert_well_formed(body)
    assert body["association"] == {
        "id": str(association_id),
        "name": Association.objects.get(pk=association_id).name,
    }
    assert body["period"] == {
        "label": "2025-01",
        "first_day": "2025-01-01",
        "last_day": "2025-01-31",
        "status": "open",
        "closed_at": None,
    }
    # January of `january_books`, written out by hand: (opening debit,
    # opening credit, debits, credits, closing debit, closing credit).
    january = {
        "1000": (0, 0, 130_000, 0, 130_000, 0),
        "1200": (0, 0, 30_000, 30_000, 0, 0),
        "2000": (0, 0, 0, 4_000, 0, 4_000),
        "2900": (0, 0, 0, 6_000, 0, 6_000),
        "3000": (0, 0, 0, 100_000, 0, 100_000),
        "4000": (0, 0, 0, 24_000, 0, 24_000),
        "6100": (0, 0, 4_000, 0, 4_000, 0),
        "1500": (0, 0, 200_000, 0, 200_000, 0),
        "1900": (0, 0, 6_000, 0, 6_000, 0),
        "3500": (0, 0, 0, 200_000, 0, 200_000),
        "4500": (0, 0, 0, 6_000, 0, 6_000),
    }
    nothing = (0, 0, 0, 0, 0, 0)
    assert _by_code(body) == {
        code: january.get(code, nothing) for _, code, _, _ in CHART
    }
    operating, reserve = body["funds"]
    assert [operating[field] for field in TOTAL_FIELDS] == [
        164_000,
        164_000,
        134_000,
        134_000,
    ]
    assert [reserve[field] for field in TOTAL_FIELDS] == [
        206_000,
        206_000,
        206_000,
        206_000,
    ]
    assert (body["closing_debit_cents"], body["closing_credit_cents"]) == (
        340_000,
        340_000,
    )

    # Closed, the month shows the same figures, and they are the stored ones.
    close(world.admin, association_id, "2025-01")
    closed = _trial_balance(client, association_id, "2025-01")
    period = Period.objects.get(pk=books.periods["2025-01"].id)
    assert period.closed_at is not None
    assert closed["period"] == {
        **body["period"],
        "status": "closed",
        "closed_at": period.closed_at.astimezone(datetime.UTC).strftime(
            "%Y-%m-%dT%H:%M:%S.%fZ"
        ),
    }
    assert ISO_UTC.fullmatch(closed["period"]["closed_at"])
    assert {**closed, "period": body["period"]} == body
    stored = _stored(period.id)
    assert len(stored) == 26
    assert _signed(closed) == stored

    # February, still open, opens with January's closing figures.
    february = _trial_balance(client, association_id, "2025-02")
    _assert_well_formed(february)
    assert february["period"]["status"] == "open"
    assert {code: figures[0] for code, figures in _signed(february).items()} == {
        code: figures[3] for code, figures in stored.items()
    }


# --- L4-7a: opening balances ---------------------------------------------------


@pytest.mark.django_db
def test_trial_balance_carries_opening_balances(world: World) -> None:
    """protects=a later month's trial balance opens with the earlier month's
    closing figures, for debit and credit balances alike;
    fails_when=any of the written-out February figures differs, in the
    response or in the stored balances;
    no_claim=one association, two months, figures chosen by hand.
    """
    books = new_books(world.admin, operating=100_000, reserve=200_000)
    association_id = books.association_id
    unit_id = world.fresh_unit(association_id)
    bill(world.admin, unit_id, "2025-01", "2025-01-01", 30_000, 6_000)
    pay(world.admin, unit_id, "2025-01-10", 30_000)
    close(world.admin, association_id, "2025-01")
    bill(world.admin, unit_id, "2025-02", "2025-02-01", 30_000, 6_000)
    pay(world.admin, unit_id, "2025-02-05", 10_000)
    invoice(
        world.admin,
        books,
        world.company.vendor_id,
        "expense_landscaping",
        "2025-02-09",
        4_000,
    )

    body = _trial_balance(world.client("accountant"), association_id, "2025-02")

    # The table of L4-7a, in cents: (opening debit, opening credit, debits,
    # credits, closing debit, closing credit) by account code.
    february = {
        "1000": (130_000, 0, 10_000, 0, 140_000, 0),
        "1200": (0, 0, 30_000, 10_000, 20_000, 0),
        "2000": (0, 0, 0, 4_000, 0, 4_000),
        "2900": (0, 6_000, 0, 6_000, 0, 12_000),
        "3000": (0, 100_000, 0, 0, 0, 100_000),
        "4000": (0, 24_000, 0, 24_000, 0, 48_000),
        "6100": (0, 0, 4_000, 0, 4_000, 0),
        "1500": (200_000, 0, 0, 0, 200_000, 0),
        "1900": (6_000, 0, 6_000, 0, 12_000, 0),
        "3500": (0, 200_000, 0, 0, 0, 200_000),
        "4500": (0, 6_000, 0, 6_000, 0, 12_000),
    }
    # Every other account is zero throughout.
    nothing = (0, 0, 0, 0, 0, 0)
    assert _by_code(body) == {
        code: february.get(code, nothing) for _, code, _, _ in CHART
    }
    _assert_well_formed(body)
    assert body["period"] == {
        "label": "2025-02",
        "first_day": "2025-02-01",
        "last_day": "2025-02-28",
        "status": "open",
        "closed_at": None,
    }
    operating, reserve = body["funds"]
    assert (operating["closing_debit_cents"], operating["closing_credit_cents"]) == (
        164_000,
        164_000,
    )
    assert (reserve["closing_debit_cents"], reserve["closing_credit_cents"]) == (
        212_000,
        212_000,
    )
    assert (body["closing_debit_cents"], body["closing_credit_cents"]) == (
        376_000,
        376_000,
    )

    # After the close of February, its 26 stored balances hold the same
    # figures: (opening, debits, credits, closing), a credit balance negative.
    result = close(world.admin, association_id, "2025-02")
    assert result["accounts"] == 26
    stored = _stored(books.periods["2025-02"].id)
    signed = {
        "1000": (130_000, 10_000, 0, 140_000),
        "1200": (0, 30_000, 10_000, 20_000),
        "2000": (0, 0, 4_000, -4_000),
        "2900": (-6_000, 0, 6_000, -12_000),
        "3000": (-100_000, 0, 0, -100_000),
        "4000": (-24_000, 0, 24_000, -48_000),
        "6100": (0, 4_000, 0, 4_000),
        "1500": (200_000, 0, 0, 200_000),
        "1900": (6_000, 6_000, 0, 12_000),
        "3500": (-200_000, 0, 0, -200_000),
        "4500": (-6_000, 0, 6_000, -12_000),
    }
    assert stored == {code: signed.get(code, (0, 0, 0, 0)) for _, code, _, _ in CHART}
    closed = _trial_balance(world.client("accountant"), association_id, "2025-02")
    assert closed["period"]["status"] == "closed"
    assert _by_code(closed) == _by_code(body)


# --- L4-7b: one statement ------------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("closed", [False, True])
def test_trial_balance_reads_the_journal_and_the_period_in_one_statement(
    world: World, closed: bool
) -> None:
    """While the trial balance response is built, exactly one SQL statement
    reads `journal_line`, and that statement also reads `ledger_period`; no
    other statement reads the period, and none reads the stored balances,
    for an open month and a closed one alike."""
    books, _ = january_books(world)
    association_id = books.association_id
    if closed:
        close(world.admin, association_id, "2025-01")
    client = world.client("admin")

    with CaptureQueriesContext(connection) as captured:
        body = _trial_balance(client, association_id, "2025-01")

    statements = [query["sql"] for query in captured.captured_queries]
    reading_lines = [sql for sql in statements if "journal_line" in sql]
    assert len(reading_lines) == 1
    assert "ledger_period" in reading_lines[0]
    # The status and the close time come from that statement's rows: nothing
    # else looks the period up.
    assert [sql for sql in statements if "ledger_period" in sql] == reading_lines
    assert not [sql for sql in statements if "period_balance" in sql]
    assert body["period"]["status"] == ("closed" if closed else "open")
    assert (body["period"]["closed_at"] is not None) == closed
    # It ran once.
    assert len([sql for sql in statements if "journal_entry" in sql]) == 1


# --- The response builder ------------------------------------------------------


def _row(
    code: str, kind: str, opening: int, debits: int, credits: int
) -> TrialBalanceRow:
    return TrialBalanceRow(
        association_id=UUID("01960000-0000-7000-8000-0000000000aa"),
        association_name="Builder Association",
        first_day=datetime.date(2025, 2, 1),
        last_day=datetime.date(2025, 2, 28),
        status="open",
        closed_at=None,
        fund_code="operating",
        fund_name="Operating fund",
        code=code,
        name=f"Account {code}",
        type=kind,
        opening_cents=opening,
        debit_cents=debits,
        credit_cents=credits,
    )


def test_the_response_builder_accepts_the_largest_exact_figure() -> None:
    """A figure of exactly 9,007,199,254,740,991 cents is answered: as an
    opening and a closing balance, and as a month's debits and credits."""
    assert MAX_SAFE_CENTS == 9007199254740991 == 2**53 - 1
    balances = build_trial_balance(
        [
            _row("1000", "asset", 9007199254740991, 0, 0),
            _row("3000", "equity", -9007199254740991, 0, 0),
        ]
    )
    (fund,) = balances["funds"]
    assert [tuple(a[field] for field in FIGURE_FIELDS) for a in fund["accounts"]] == [
        (9007199254740991, 0, 0, 0, 9007199254740991, 0),
        (0, 9007199254740991, 0, 0, 0, 9007199254740991),
    ]
    assert [fund[field] for field in TOTAL_FIELDS] == [
        0,
        0,
        9007199254740991,
        9007199254740991,
    ]
    assert balances["closing_debit_cents"] == 9007199254740991
    assert balances["period"]["label"] == "2025-02"

    month = build_trial_balance(
        [
            _row("4000", "revenue", 0, 0, 9007199254740991),
            _row("6100", "expense", 0, 9007199254740991, 0),
        ]
    )
    (fund,) = month["funds"]
    assert [tuple(a[field] for field in FIGURE_FIELDS) for a in fund["accounts"]] == [
        (0, 0, 0, 9007199254740991, 0, 9007199254740991),
        (0, 0, 9007199254740991, 0, 9007199254740991, 0),
    ]
    assert [fund[field] for field in TOTAL_FIELDS] == [9007199254740991] * 4
    assert month["closing_credit_cents"] == 9007199254740991


@pytest.mark.parametrize(
    "rows",
    [
        # An opening balance, a debit total and a credit total one cent over.
        [_row("1000", "asset", 9007199254740992, 0, 0)],
        [_row("3000", "equity", -9007199254740992, 0, 0)],
        [_row("6100", "expense", 0, 9007199254740992, 0)],
        [_row("4000", "revenue", 0, 0, 9007199254740992)],
        # Every row within the limit, and a closing balance one cent over.
        [_row("1000", "asset", 9007199254740991, 1, 0)],
        # Every row within the limit, and their total one cent over.
        [
            _row("6100", "expense", 0, 4503599627370496, 0),
            _row("6110", "expense", 0, 4503599627370496, 0),
        ],
    ],
)
def test_the_response_builder_refuses_a_figure_above_it(
    rows: list[TrialBalanceRow],
) -> None:
    """A figure of 9,007,199,254,740,992 cents, in a row or in a total, is
    refused."""
    with pytest.raises(FigureTooLarge):
        build_trial_balance(rows)


@pytest.mark.django_db
def test_trial_balance_answers_500_for_a_figure_too_large(
    world: World, books: Books, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The endpoint refuses to answer with a figure a browser would not read
    exactly: 500 `{"detail": "figure too large"}`."""
    client = world.client("admin")
    monkeypatch.setattr(
        ledger_api,
        "trial_balance_rows",
        lambda association_id, first_day: [
            _row("1000", "asset", 0, 9007199254740992, 0),
            _row("3000", "equity", 0, 0, 9007199254740992),
        ],
    )
    response = client.get(
        _trial_balance_url(books.association_id), {"period": "2025-01"}
    )
    assert response.status_code == 500
    assert response.json() == {"detail": "figure too large"}


# --- U2-9: the groups of a fund -------------------------------------------------

# The order the groups of a fund stand in, written out by hand from
# docs/specs/u2-bills-and-trial-balance.md.
GROUP_ORDER = ["asset", "liability", "equity", "revenue", "expense"]


@pytest.mark.django_db
def test_trial_balance_groups_the_accounts_of_a_fund_by_type(world: World) -> None:
    """protects=U2-9: a trial balance can be read down in five groups, each
    with subtotals that are the sums of its own accounts, and the groups
    together are the fund;
    fails_when=a fund's groups are not in the order assets, liabilities,
    fund balance, income, expenses, a figure of a group is not the sum of
    that figure over the accounts of its type, an account is left out of
    its group or counted in another, or the groups' figures do not sum to
    the fund's four totals;
    no_claim=January of `january_books`, in both funds, whose chart has an
    account of every type; a fund that lacks a type is the builder's test.
    """
    books, _ = january_books(world)
    body = _trial_balance(world.client("read_only"), books.association_id, "2025-01")

    _assert_well_formed(body)
    for fund in body["funds"]:
        groups = fund["groups"]
        assert [group["type"] for group in groups] == GROUP_ORDER
        for group in groups:
            assert set(group) == {"type", *TOTAL_FIELDS}
            of_type = [
                account
                for account in fund["accounts"]
                if account["type"] == group["type"]
            ]
            assert of_type, group["type"]
            for field in TOTAL_FIELDS:
                assert group[field] == sum(account[field] for account in of_type), (
                    group["type"],
                    field,
                )
        for field in TOTAL_FIELDS:
            assert sum(group[field] for group in groups) == fund[field], field

    # January of `january_books`, written out by hand: (debits, credits,
    # closing debit, closing credit) of each group.
    def figures(fund: dict[str, Any]) -> dict[str, tuple[int, ...]]:
        return {
            group["type"]: tuple(group[field] for field in TOTAL_FIELDS)
            for group in fund["groups"]
        }

    operating, reserve = body["funds"]
    assert figures(operating) == {
        "asset": (160_000, 30_000, 130_000, 0),
        "liability": (0, 10_000, 0, 10_000),
        "equity": (0, 100_000, 0, 100_000),
        "revenue": (0, 24_000, 0, 24_000),
        "expense": (4_000, 0, 4_000, 0),
    }
    assert figures(reserve) == {
        "asset": (206_000, 0, 206_000, 0),
        "liability": (0, 0, 0, 0),
        "equity": (0, 200_000, 0, 200_000),
        "revenue": (0, 6_000, 0, 6_000),
        "expense": (0, 0, 0, 0),
    }


def test_the_response_builder_groups_by_type_and_sets_nothing_off() -> None:
    """protects=U2-9: a group's two closing figures are each the sum of
    their own column, so that an account standing on its contrary side is
    seen and not hidden in a net figure; and a type with no account has no
    group;
    fails_when=the group of liabilities, with account 2000 closing in
    credit and account 2900 closing in debit, holds one net figure, or a
    figure that is not the sum of its column; a group is made for a type
    that has no account; or the groups follow the order of the rows and
    not the stated order;
    no_claim=rows written in the test, of one fund; no database is read.
    """
    body = build_trial_balance(
        [
            # Opens with 500 in debit and closes with 600.
            _row("1000", "asset", 500, 200, 100),
            # Accounts payable: opens with 300 in credit, closes with 400.
            _row("2000", "liability", -300, 50, 150),
            # Due to (from) reserve fund, on its contrary side: opens with
            # 80 in debit and closes with 100.
            _row("2900", "liability", 80, 20, 0),
            # Opens with 280 in credit and closes with 300.
            _row("3000", "equity", -280, 0, 20),
        ]
    )
    (fund,) = body["funds"]
    assert fund["groups"] == [
        {
            "type": "asset",
            "debit_cents": 200,
            "credit_cents": 100,
            "closing_debit_cents": 600,
            "closing_credit_cents": 0,
        },
        {
            "type": "liability",
            "debit_cents": 70,
            "credit_cents": 150,
            # 2900 stands in debit and 2000 in credit: both are shown, and
            # neither is 300, the net of the two.
            "closing_debit_cents": 100,
            "closing_credit_cents": 400,
        },
        {
            "type": "equity",
            "debit_cents": 0,
            "credit_cents": 20,
            "closing_debit_cents": 0,
            "closing_credit_cents": 300,
        },
    ]
    assert [fund[field] for field in TOTAL_FIELDS] == [270, 270, 700, 700]

    # Rows that come in another order than the groups': the groups are in
    # the stated order all the same, and hold only the types that came.
    mixed = build_trial_balance(
        [
            _row("6100", "expense", 0, 40, 0),
            _row("4000", "revenue", 0, 0, 40),
            _row("1000", "asset", 0, 40, 40),
        ]
    )
    (fund,) = mixed["funds"]
    assert [group["type"] for group in fund["groups"]] == [
        "asset",
        "revenue",
        "expense",
    ]
    assert [account["code"] for account in fund["accounts"]] == [
        "6100",
        "4000",
        "1000",
    ]


# --- The periods ---------------------------------------------------------------


@pytest.mark.django_db
def test_periods_are_listed_in_date_order(world: World) -> None:
    """The periods endpoint lists every period of the ledger in date order,
    each with its label, its first and last day, its status and, once
    closed, the time it was closed."""
    books, _ = january_books(world)
    association_id = books.association_id
    close(world.admin, association_id, "2025-01")
    closed_at = Period.objects.get(pk=books.periods["2025-01"].id).closed_at
    assert closed_at is not None

    response = world.client("manager").get(_periods_url(association_id))

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"items"}
    last_days = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    assert body["items"] == [
        {
            "label": f"2025-{month:02d}",
            "first_day": f"2025-{month:02d}-01",
            "last_day": f"2025-{month:02d}-{last_days[month - 1]}",
            "status": "closed" if month == 1 else "open",
            "closed_at": (
                closed_at.astimezone(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
                if month == 1
                else None
            ),
        }
        for month in range(1, 13)
    ]
    assert ISO_UTC.fullmatch(body["items"][0]["closed_at"])


# --- L4-8: who may read, and what is not found ---------------------------------


@pytest.mark.django_db
def test_ledger_endpoints_need_a_session_and_a_ledger_of_the_company(
    world: World, books: Books, two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """Both endpoints answer 401 without a session, and 404 for another
    company's association and for an association with no ledger. The trial
    balance also answers 404 for a Month with no period and 422 for anything
    that is not a Month. All four roles can read both."""
    association_id = books.association_id
    january = {"period": "2025-01"}
    for url, query in (
        (_periods_url(association_id), None),
        (_trial_balance_url(association_id), january),
    ):
        response = api_client.get(url, query)
        assert response.status_code == 401
        assert response.json() == {"detail": "Unauthorized"}

    for role in ROLES:
        client = world.client(role)
        periods = client.get(_periods_url(association_id))
        assert periods.status_code == 200, role
        assert len(periods.json()["items"]) == 12
        balance = client.get(_trial_balance_url(association_id), january)
        assert balance.status_code == 200, role
        assert balance.json()["period"]["label"] == "2025-01"

    client = world.client("admin")
    not_found = {"detail": "not found"}
    no_ledger = new_association(world.admin)
    missing = UUID("01960000-0000-7000-8000-00000000dead")
    # Company B's first association has a ledger of its own.
    for other in (two_companies.b.association_ids[0], no_ledger, missing):
        for url, query in (
            (_periods_url(other), None),
            (_trial_balance_url(other), january),
        ):
            response = client.get(url, query)
            assert response.status_code == 404, url
            assert response.json() == not_found

    # A Month the ledger has no period for: the year after, the year before.
    for period in ("2030-01", "2026-01", "2024-12"):
        response = client.get(_trial_balance_url(association_id), {"period": period})
        assert response.status_code == 404, period
        assert response.json() == not_found
    # Not a Month.
    for period in ("2025-13", "1999-12", "0000-01", "2025-1", "2025-01-01", "", "x"):
        response = client.get(_trial_balance_url(association_id), {"period": period})
        assert response.status_code == 422, period
    # No period at all, and an id that is not one.
    assert client.get(_trial_balance_url(association_id)).status_code == 422
    assert client.get("/api/associations/not-an-id/periods").status_code == 422
    assert (
        client.get("/api/associations/not-an-id/trial-balance", january).status_code
        == 422
    )


@pytest.mark.django_db
def test_ledger_endpoints_change_nothing(world: World) -> None:
    """Reading the periods and the trial balance writes no row of the
    ledger, and neither endpoint accepts a POST."""
    books, _ = january_books(world)
    association_id = books.association_id
    client = world.client("admin")
    with CaptureQueriesContext(connection) as captured:
        assert client.get(_periods_url(association_id)).status_code == 200
        _trial_balance(client, association_id, "2025-01")
    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    written = [
        query["sql"]
        for query in captured.captured_queries
        if query["sql"].lstrip().upper().startswith(changing)
    ]
    # The session is the only thing a read may touch.
    assert all("django_session" in sql for sql in written), written
    for url in (_periods_url(association_id), _trial_balance_url(association_id)):
        assert client.post(url, {}).status_code == 405
