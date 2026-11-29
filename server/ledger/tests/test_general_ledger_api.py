"""The general ledger of one month
(docs/specs/b1-the-boards-monthly-list.md, B1-3 and the ledger's part of
B1-4 to B1-7): every account of the chart with its row of the trial
balance and the lines that row is made of, read by one statement, so that
an answer is one moment of the books.
"""

import datetime
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.actor import Actor
from actions.tests.world import ROLES, World, table_counts
from conftest import ApiClient, TwoCompanies, executed
from ledger import api as ledger_api
from ledger.api import (
    MAX_SAFE_CENTS,
    EntryLineRow,
    GeneralLedgerRow,
    TrialBalanceRow,
    general_ledger_rows,
)
from ledger.tests.books import (
    Books,
    books_of,
    insert_entry,
    insert_line,
    new_association,
    new_books,
    run_sql,
)
from ledger.tests.documents import bill_payload
from ledger.tests.payments import approve, new_bill, pay_bill
from ledger.tests.year_end import close_year, ready_to_close
from tenancy.context import set_company

MISSING = UUID("01960000-0000-7000-8000-00000000dead")
NOT_FOUND = {"detail": "not found"}
TOO_LARGE = {"detail": "figure too large"}
CHANGING = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
BODY_FIELDS = {"association", "period", "complete", "max_lines", "funds"}
FUND_FIELDS = {"code", "name", "debit_cents", "credit_cents", "accounts"}
FIGURES = (
    "opening_debit_cents",
    "opening_credit_cents",
    "debit_cents",
    "credit_cents",
    "closing_debit_cents",
    "closing_credit_cents",
)
ACCOUNT_FIELDS = {"code", "name", "type", *FIGURES, "lines"}
LINE_FIELDS = {
    "id",
    "entry_date",
    "memo",
    "unit_label",
    "vendor_name",
    "debit_cents",
    "credit_cents",
    "posted_by",
}


def _url(association_id: UUID | str) -> str:
    return f"/api/associations/{association_id}/general-ledger"


def _ledger(client: ApiClient, association_id: UUID, period: str) -> dict[str, Any]:
    """The general ledger of a month, which must be answered, with the
    fields of every part of it held to the spec's."""
    response = client.get(_url(association_id), {"period": period})
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == BODY_FIELDS
    for fund in body["funds"]:
        assert set(fund) == FUND_FIELDS
        for account in fund["accounts"]:
            assert set(account) == ACCOUNT_FIELDS
            for line in account["lines"]:
                assert set(line) == LINE_FIELDS
    return body


def _accounts(body: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Every account of a general ledger or a trial balance, by its code."""
    return {
        account["code"]: account
        for fund in body["funds"]
        for account in fund["accounts"]
    }


def _trial_balance(
    client: ApiClient, association_id: UUID, period: str
) -> dict[str, Any]:
    response = client.get(
        f"/api/associations/{association_id}/trial-balance", {"period": period}
    )
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    return body


def _entries(
    client: ApiClient, association_id: UUID, code: str, period: str
) -> list[dict[str, Any]]:
    """Every line the entries' endpoint gives an account for a month, all
    its pages together, two lines to a page so that most accounts take
    several."""
    items: list[dict[str, Any]] = []
    cursor: str | None = None
    for _ in range(1_000):
        query: dict[str, Any] = {"period": period, "limit": 2}
        if cursor is not None:
            query["cursor"] = cursor
        response = client.get(
            f"/api/associations/{association_id}/accounts/{code}/entries", query
        )
        assert response.status_code == 200, response.content
        items += response.json()["items"]
        cursor = response.json()["next_cursor"]
        if cursor is None:
            return items
    raise AssertionError("the entries did not end")


def _post(
    actor: Actor,
    books: Books,
    entry_date: str,
    memo: str,
    debit: str,
    credit: str,
    cents: int,
) -> None:
    """Post a general entry of two lines with a memo of its own, which must
    succeed."""
    executed(
        "post_journal_entry",
        books.entry(
            (debit, "debit", cents),
            (credit, "credit", cents),
            entry_date=entry_date,
            memo=memo,
        ),
        actor,
    )


def _signed(account: dict[str, Any], which: str) -> int:
    """A balance of an account with its side: above zero for a debit."""
    return int(account[f"{which}_debit_cents"]) - int(account[f"{which}_credit_cents"])


def _books_of_two_years(world: World) -> tuple[Books, UUID]:
    """The books of U2-5: the year 2025 of `ready_to_close`, closed, and
    2026 open, whose February holds entries on its first and its last day,
    an assessment, a payment by the owner, and a bill that is approved and
    paid, with one entry on each of the two days beside the month. Returns
    the books and the association's id."""
    admin = world.admin
    year = ready_to_close(world)
    association_id = year.association_id
    close_year(admin, association_id)
    books = books_of(association_id)
    cash, expense = "operating_cash", "expense_plumbing"
    _post(admin, books, "2026-01-31", "The day before February", expense, cash, 101)
    _post(admin, books, "2026-02-01", "The first of February", expense, cash, 102)
    _post(admin, books, "2026-02-28", "The last of February", expense, cash, 103)
    _post(admin, books, "2026-03-01", "The day after February", expense, cash, 104)
    executed(
        "bill_assessment",
        bill_payload(year.unit_id, "2026-02", "2026-02-01", 30_000, 6_000),
        admin,
    )
    executed(
        "record_owner_payment",
        {
            "unit_id": str(year.unit_id),
            "received_date": "2026-02-10",
            "amount_cents": 20_000,
            "method": "ach",
            "reference": None,
        },
        admin,
    )
    roofing = new_bill(
        admin, books, year.roofer_id, 900, "2026-02-15", "expense_roofing"
    )
    approve(world.actors["manager"], roofing, "2026-02-16")
    pay_bill(world.actors["accountant"], roofing, "2026-02-20", 900)
    return books, association_id


# --- B1-3: the general ledger and the trial balance ------------------------------


@pytest.mark.django_db
def test_the_general_ledger_is_the_trial_balance_with_its_lines(
    world: World,
) -> None:
    """protects=B1-3 and ledger rule 8: the general ledger is the ledger
    behind the trial balance: every account of the chart in the trial
    balance's order with that balance's six figures, and under each the
    lines its Debits and Credits are made of, as the account's entries
    give them, and nothing of another association's books;
    fails_when=in a closed month, an open month or the January that holds
    the entry closing a fiscal year, a fund or an account is missing, out
    of order or not one of the 26, a figure of an account differs from its
    row of the trial balance, its lines differ in any field or in their
    order from all pages of the account's entries, the debits or the
    credits of its lines do not add up to its two figures, its opening
    balance plus its debits less its credits is not its closing balance,
    a fund's two totals are not the trial balance's, an account with no
    line is left out, or a line of a second association of the same
    company, under the same code, is in the first's general ledger;
    no_claim=the books of U2-5, two fiscal years of one association with a
    few entries in five of its months, and one entry of a second
    association; the trial balance and the entries are the endpoints' own,
    whose figures their own tests hold.
    """
    admin = world.admin
    _, association_id = _books_of_two_years(world)
    # A second association of the same company, with a line under the
    # same two codes in the closed March of 2025.
    other = new_books(admin, operating=50_000)
    _post(
        admin,
        other,
        "2025-03-15",
        "The other association's pipe",
        "expense_plumbing",
        "operating_cash",
        777,
    )
    client = world.client("read_only")

    months = {
        "2025-03": "closed",
        "2025-12": "closed",
        "2026-01": "open",
        "2026-02": "open",
        "2026-03": "open",
    }
    moved: dict[str, int] = {}
    empty: dict[str, int] = {}
    for period, status in months.items():
        body = _ledger(client, association_id, period)
        balance = _trial_balance(client, association_id, period)
        assert body["association"] == balance["association"]
        assert body["period"] == balance["period"]
        assert body["period"]["status"] == status
        assert (body["complete"], body["max_lines"]) == (True, 10_000)
        # The funds and the accounts of the trial balance, in its order.
        assert [(fund["code"], fund["name"]) for fund in body["funds"]] == [
            (fund["code"], fund["name"]) for fund in balance["funds"]
        ]
        assert [
            [account["code"] for account in fund["accounts"]] for fund in body["funds"]
        ] == [
            [account["code"] for account in fund["accounts"]]
            for fund in balance["funds"]
        ]
        assert len(_accounts(body)) == 26
        for fund, of_balance in zip(body["funds"], balance["funds"], strict=True):
            assert fund["debit_cents"] == of_balance["debit_cents"], period
            assert fund["credit_cents"] == of_balance["credit_cents"], period
        rows = _accounts(balance)
        for code, account in _accounts(body).items():
            where = (period, code)
            row = rows[code]
            for field in ("name", "type", *FIGURES):
                assert account[field] == row[field], (*where, field)
            # Its lines are the account's entries, field for field and in
            # order, all pages together.
            lines = account["lines"]
            assert lines == _entries(client, association_id, code, period), where
            assert (
                sum(line["debit_cents"] for line in lines) == account["debit_cents"]
            ), where
            assert (
                sum(line["credit_cents"] for line in lines) == account["credit_cents"]
            ), where
            assert _signed(account, "opening") + account["debit_cents"] - account[
                "credit_cents"
            ] == _signed(account, "closing"), where
            for which in ("opening", "closing"):
                assert 0 in (
                    account[f"{which}_debit_cents"],
                    account[f"{which}_credit_cents"],
                ), where
            moved[period] = moved.get(period, 0) + len(lines)
            empty[period] = empty.get(period, 0) + (0 if lines else 1)
    # Every month has lines to show and accounts with none, which are
    # listed all the same.
    assert all(count > 0 for count in moved.values()), moved
    assert all(count > 0 for count in empty.values()), empty

    # January 2026 holds the entry that closed 2025.
    january = _accounts(_ledger(client, association_id, "2026-01"))
    assert [
        (line["entry_date"], line["memo"], line["credit_cents"])
        for line in january["3000"]["lines"]
    ] == [("2026-01-01", "Close of fiscal year 2025-01", 41_900)]

    # Cash in February 2026, oldest first by day and then id: the entry of
    # the 28th was posted before those of the 10th and the 20th.
    february = _accounts(_ledger(client, association_id, "2026-02"))
    assert [
        (line["entry_date"], line["memo"]) for line in february["1000"]["lines"]
    ] == [
        ("2026-02-01", "The first of February"),
        ("2026-02-10", "Payment received"),
        ("2026-02-28", "The last of February"),
    ]
    # An entry names its unit, its vendor and who posted it.
    assert february["1200"]["lines"]
    for line in february["1200"]["lines"]:
        assert line["unit_label"] is not None and line["vendor_name"] is None
        assert line["posted_by"] == world.emails["admin"]
    paid = [line for line in february["2500"]["lines"] if line["debit_cents"] > 0]
    assert [(line["vendor_name"] is not None, line["posted_by"]) for line in paid] == [
        (True, world.emails["accountant"])
    ]

    # The second association's line is in its own general ledger of March
    # 2025 and in neither account of the first's.
    theirs = _accounts(_ledger(client, other.association_id, "2025-03"))
    assert [line["memo"] for line in theirs["1000"]["lines"]] == [
        "The other association's pipe"
    ]
    assert [line["memo"] for line in theirs["6200"]["lines"]] == [
        "The other association's pipe"
    ]
    ours = _accounts(_ledger(client, association_id, "2025-03"))
    their_ids = {line["id"] for account in theirs.values() for line in account["lines"]}
    our_ids = {line["id"] for account in ours.values() for line in account["lines"]}
    assert len(their_ids) == 2 and our_ids
    assert their_ids.isdisjoint(our_ids)
    assert ours["1000"]["lines"] == [] and ours["6200"]["lines"] == []


# --- B1-4: one rule for a month, and its edges -----------------------------------


@pytest.mark.django_db
def test_a_line_is_in_a_months_general_ledger_by_the_one_rule(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=B1-4, Bills page rule 6 and the rule that an answer is one
    moment: a line is in a month's general ledger by the rule the trial
    balance has, and the ledger's figures are the trial balance's own
    statement, taken by its name when the reading is asked, so that
    whoever changes either changes the general ledger with it;
    fails_when=a line dated the day before the month's first day is among
    the month's lines or is not in the opening balance, one dated on its
    first or its last day is not a line or is in the opening balance, one
    dated the day after is a line or is in a balance of the month; the
    general ledger still lists a line after `ledger.api.LINE_IN_PERIOD_SQL`
    is replaced by a condition no line meets, or its figures then move;
    or the general ledger still answers after `ledger.api._TRIAL_BALANCE_SQL`
    is replaced by a copy of itself whose condition no row meets: it
    holds a copy of that statement;
    no_claim=the books of U2-5, around February 2026; each rule is
    replaced for the length of the test.
    """
    _, association_id = _books_of_two_years(world)
    client = world.client("read_only")

    def cash(period: str) -> dict[str, Any]:
        return _accounts(_ledger(client, association_id, period))["1000"]

    january, february, march = cash("2026-01"), cash("2026-02"), cash("2026-03")
    memos = [line["memo"] for line in february["lines"]]
    assert memos[0] == "The first of February"
    assert memos[-1] == "The last of February"
    assert "The day before February" not in memos
    assert "The day after February" not in memos
    assert [line["memo"] for line in january["lines"]] == ["The day before February"]
    assert [line["memo"] for line in march["lines"]] == ["The day after February"]
    # The day before is in February's opening balance: January closes
    # with it. The first and the last day are not: they are the month's
    # own credits. The day after is in no balance of February.
    assert _signed(february, "opening") == _signed(january, "closing")
    assert _signed(january, "closing") == _signed(january, "opening") - 101
    assert february["credit_cents"] == 102 + 103
    assert february["debit_cents"] == 20_000
    assert _signed(february, "closing") == _signed(february, "opening") + 20_000 - 205
    assert _signed(march, "opening") == _signed(february, "closing")
    assert _signed(march, "closing") == _signed(february, "closing") - 104

    def figures(period: str) -> list[tuple[Any, ...]]:
        body = _ledger(client, association_id, period)
        return [
            (
                account["code"],
                *(account[figure] for figure in FIGURES),
            )
            for account in _accounts(body).values()
        ] + [
            (fund["code"], fund["debit_cents"], fund["credit_cents"])
            for fund in body["funds"]
        ]

    before = figures("2026-02")
    # The rule replaced by a condition no line meets: no line in any
    # account, and the figures as they were, since they are the trial
    # balance's statement, built with the rule as it was.
    with monkeypatch.context() as patched:
        patched.setattr(
            ledger_api, "LINE_IN_PERIOD_SQL", "e.entry_date < p.first_day AND FALSE"
        )
        body = _ledger(client, association_id, "2026-02")
        assert [account["lines"] for account in _accounts(body).values()] == [[]] * 26
        assert body["complete"] is True
        assert figures("2026-02") == before
    assert len(cash("2026-02")["lines"]) == 3

    # The trial balance's statement replaced by a copy of itself whose
    # condition no row meets: the trial balance answers 404, and so does
    # the general ledger, which takes that statement by its name.
    emptied = ledger_api._TRIAL_BALANCE_SQL.replace(
        "WHERE p.association_id = %s", "WHERE FALSE AND p.association_id = %s"
    )
    assert emptied != ledger_api._TRIAL_BALANCE_SQL
    monkeypatch.setattr(ledger_api, "_TRIAL_BALANCE_SQL", emptied)
    for url in (
        f"/api/associations/{association_id}/trial-balance",
        _url(association_id),
    ):
        response = client.get(url, {"period": "2026-02"})
        assert response.status_code == 404, url
        assert response.json() == NOT_FOUND


# --- B1-5: who reads, and what is refused ----------------------------------------


@pytest.mark.django_db
def test_the_general_ledger_is_read_by_the_companys_staff_and_refuses_the_rest(
    world: World,
    two_companies: TwoCompanies,
    api_client: ApiClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=B1-5 and ledger rule 8: the general ledger is read by any
    staff member of the company and by nobody else, for a month the ledger
    has, and never with an amount a browser would misread;
    fails_when=the reading answers without a session or refuses a role,
    answers for another company's association, for one with no ledger, for
    one that does not exist or for a month with no period, accepts an id
    that is no id or a month that is missing or not well formed, accepts a
    POST, or sends an amount one cent above the largest a browser reads
    exactly, as a line or as a figure;
    no_claim=the fixture's first association; no command records an
    amount above the limit, so the function that reads the rows is
    replaced.
    """
    association_id = world.association_id
    url = _url(association_id)
    january = {"period": "2025-01"}

    response = api_client.get(url, january)
    assert response.status_code == 401
    assert response.json() == {"detail": "Unauthorized"}
    for role in ROLES:
        body = _ledger(world.client(role), association_id, "2025-01")
        cash = _accounts(body)["1000"]
        # The fixture's opening entry, its general entry and the reversal
        # of it, and the owner's payment.
        assert [line["memo"] for line in cash["lines"]] == [
            "Opening balances",
            "Payment received",
            "Alder landscaping, paid from operating cash",
            "Posted in error",
        ], role

    client = world.client("read_only")
    set_company(world.company.id)
    no_ledger = new_association(world.admin)
    # Company B's first association has a ledger of its own.
    for other in (two_companies.b.association_ids[0], no_ledger, MISSING):
        response = client.get(_url(other), january)
        assert response.status_code == 404, other
        assert response.json() == NOT_FOUND
    for period in ("2030-01", "2026-01", "2024-12"):
        response = client.get(url, {"period": period})
        assert response.status_code == 404, period
        assert response.json() == NOT_FOUND

    assert client.get(_url("not-an-id"), january).status_code == 422
    assert client.get(url).status_code == 422
    for period in ("2025-13", "2025-1", "x", "", "2025-01-01", "1999-12"):
        response = client.get(url, {"period": period})
        assert response.status_code == 422, period
    assert client.post(url, {}).status_code == 405

    # An amount above the largest a browser reads exactly is not sent.
    def row(amount_cents: int, debit_cents: int = 0) -> GeneralLedgerRow:
        return GeneralLedgerRow(
            account=TrialBalanceRow(
                association_id=association_id,
                association_name="Alder Association 1",
                first_day=datetime.date(2025, 1, 1),
                last_day=datetime.date(2025, 1, 31),
                status="open",
                closed_at=None,
                fund_code="operating",
                fund_name="Operating fund",
                code="1000",
                name="Operating cash",
                type="asset",
                opening_cents=0,
                debit_cents=debit_cents,
                credit_cents=0,
            ),
            line=EntryLineRow(
                id=MISSING,
                entry_date=datetime.date(2025, 1, 10),
                memo="Too large",
                unit_label=None,
                vendor_name=None,
                amount_cents=amount_cents,
                actor_type="system",
                actor_id=None,
            ),
        )

    rows = [row(MAX_SAFE_CENTS), row(-MAX_SAFE_CENTS)]
    monkeypatch.setattr(
        ledger_api, "general_ledger_rows", lambda *args: (len(rows), rows)
    )
    body = _ledger(client, association_id, "2025-01")
    assert [
        (line["debit_cents"], line["credit_cents"])
        for line in _accounts(body)["1000"]["lines"]
    ] == [(9007199254740991, 0), (0, 9007199254740991)]
    for amount_cents in (MAX_SAFE_CENTS + 1, -MAX_SAFE_CENTS - 1):
        rows[:] = [row(5), row(amount_cents)]
        response = client.get(url, january)
        assert response.status_code == 500, amount_cents
        assert response.json() == TOO_LARGE
    # A figure of an account, with lines a browser reads.
    rows[:] = [row(5, MAX_SAFE_CENTS + 1)]
    response = client.get(url, january)
    assert response.status_code == 500
    assert response.json() == TOO_LARGE


# --- B1-6: nothing is written, and the statements are counted --------------------


def _statements(client: ApiClient, association_id: UUID, period: str) -> list[str]:
    """Every statement one read of the general ledger sends, held to this:
    none changes a row but the session's, and none names an audit entry or
    a date of today."""
    with CaptureQueriesContext(connection) as captured:
        _ledger(client, association_id, period)
    every = [entry["sql"] for entry in captured.captured_queries]
    written = [sql for sql in every if sql.lstrip().upper().startswith(CHANGING)]
    assert all("django_session" in sql for sql in written), written
    for sql in every:
        assert "audit_entry" not in sql, sql
        assert "current_date" not in sql.lower(), sql
    return every


def _reading_lines(every: list[str]) -> list[str]:
    return [sql for sql in every if "journal_line" in sql]


def _raw_lines(
    books: Books, period: str, count: int, role: str = "expense_plumbing"
) -> None:
    """`count` lines dated in `period`, written by raw SQL in entries that
    balance in their fund: pairs of a debit of the account with `role` and
    a credit of the cash account of that account's fund, and one entry of
    three lines where `count` is odd."""
    in_reserve = books.accounts[role].fund_id == books.accounts["reserve_cash"].fund_id
    cash = "reserve_cash" if in_reserve else "operating_cash"
    for number in range(count // 2 - (count % 2)):
        entry_id = insert_entry(books, f"{period}-{number % 27 + 2:02d}", 2)
        insert_line(books, entry_id, 1, role, 10)
        insert_line(books, entry_id, 2, cash, -10)
    if count % 2:
        entry_id = insert_entry(books, f"{period}-15", 3)
        insert_line(books, entry_id, 1, role, 10)
        insert_line(books, entry_id, 2, role, 10)
        insert_line(books, entry_id, 3, cash, -20)


@pytest.mark.django_db
def test_the_general_ledger_changes_nothing_and_reads_the_journal_once(
    world: World,
) -> None:
    """protects=B1-6, Bills page rule 7 and the rule that an answer is one
    moment: reading the general ledger writes nothing, reads no audit
    entry and no date of today, and reads the journal in one statement
    however many accounts hold lines and however long the month;
    fails_when=a read inserts, updates or deletes anything but the
    session, a table's row count moves, a statement names `audit_entry`
    or `CURRENT_DATE`, more than one statement names `journal_line` with
    lines in two accounts or in twenty, or the number of statements
    differs between a month of ten lines and of a thousand posted by the
    same actors: an account or a line has a statement of its own;
    no_claim=the lines are written by raw SQL in balanced entries, by the
    system actor, beside the opening entry of the staff member who set
    the ledger up; how long the statement takes is not measured here.
    """
    admin = world.admin
    books = new_books(admin, operating=5_000_000, reserve=1_000_000)
    association_id = books.association_id
    client = world.client("read_only")
    set_company(world.company.id)

    # January: the opening entry's four lines and six more, ten lines in
    # two accounts beside the opening entry's.
    _raw_lines(books, "2025-01", 6)
    counts = table_counts()
    few = _statements(client, association_id, "2025-01")
    assert len(_reading_lines(few)) == 1
    body = _ledger(client, association_id, "2025-01")
    assert sum(len(account["lines"]) for account in _accounts(body).values()) == 10
    set_company(world.company.id)
    assert table_counts() == counts

    # A thousand lines, posted by the same two actors: the same statements.
    _raw_lines(books, "2025-01", 990)
    counts = table_counts()
    many = _statements(client, association_id, "2025-01")
    assert len(_reading_lines(many)) == 1
    assert len(many) == len(few)
    body = _ledger(client, association_id, "2025-01")
    lines = [line for account in _accounts(body).values() for line in account["lines"]]
    assert len(lines) == 1_000
    assert {line["posted_by"] for line in lines} == {world.emails["admin"], "system"}
    set_company(world.company.id)
    assert table_counts() == counts

    # Lines in two accounts of a month, and then in twenty: one statement
    # reads the journal either way.
    _raw_lines(books, "2025-02", 4)
    two = _statements(client, association_id, "2025-02")
    body = _ledger(client, association_id, "2025-02")
    assert sum(1 for account in _accounts(body).values() if account["lines"]) == 2
    assert len(_reading_lines(two)) == 1
    plain = sorted(
        role
        for role, account in books.accounts.items()
        if account.subledger == "none" and not role.endswith("_cash")
    )
    # Eighteen accounts of both funds, each against its fund's cash account.
    for role in plain[:18]:
        _raw_lines(books, "2025-03", 2, role)
    twenty = _statements(client, association_id, "2025-03")
    body = _ledger(client, association_id, "2025-03")
    assert sum(1 for account in _accounts(body).values() if account["lines"]) == 20
    assert len(_reading_lines(twenty)) == 1
    assert len(twenty) == len(two)


# --- B1-7: the limit --------------------------------------------------------------


@pytest.mark.django_db
def test_the_general_ledger_holds_no_more_lines_than_its_limit(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=B1-7: a month of more lines than the limit is not sent cut
    off as if it were whole, and is not read whole to be dropped: the
    reading says that the month is past the limit, still gives every
    account its figures, and its statement looks at no more than one line
    past the limit;
    fails_when=a month of as many lines as the limit is not answered
    whole, a month of one more is answered with a line or with `complete`
    true, its figures are not the trial balance's, `max_lines` is not the
    limit, `general_ledger_rows` returns a line past the limit or leaves
    an account's row out, or the one statement holds no `LIMIT` of one
    past the limit, or returns more rows than the chart has accounts when
    it is run again for a month past it;
    no_claim=the limit is replaced by 5 for the length of the test; the
    lines are written by raw SQL; the real limit, 10,000 lines, is not
    reached.
    """
    admin = world.admin
    books = new_books(admin, operating=5_000_000)
    association_id = books.association_id
    client = world.client("read_only")
    assert ledger_api.MAX_REPORT_LINES == 10_000
    assert _ledger(client, association_id, "2025-02")["max_lines"] == 10_000
    monkeypatch.setattr(ledger_api, "MAX_REPORT_LINES", 5)
    set_company(world.company.id)

    def figures(body: dict[str, Any]) -> dict[str, tuple[int, ...]]:
        return {
            code: tuple(account[figure] for figure in FIGURES)
            for code, account in _accounts(body).items()
        }

    def read(period: str) -> tuple[int, list[GeneralLedgerRow]]:
        set_company(world.company.id)
        year, month = (int(part) for part in period.split("-"))
        return general_ledger_rows(association_id, datetime.date(year, month, 1), 5)

    # A month of five lines is answered whole.
    _raw_lines(books, "2025-02", 5)
    body = _ledger(client, association_id, "2025-02")
    assert (body["complete"], body["max_lines"]) == (True, 5)
    assert sum(len(account["lines"]) for account in _accounts(body).values()) == 5
    found, rows = read("2025-02")
    assert found == 5
    assert len([row for row in rows if row.line is not None]) == 5
    assert len({row.account.code for row in rows}) == 26

    # A month of six: no line in any account, and the figures are still
    # the trial balance's.
    _raw_lines(books, "2025-03", 6)
    body = _ledger(client, association_id, "2025-03")
    assert (body["complete"], body["max_lines"]) == (False, 5)
    assert [account["lines"] for account in _accounts(body).values()] == [[]] * 26
    assert figures(body) == figures(_trial_balance(client, association_id, "2025-03"))
    assert figures(body)["1000"][3] == 30
    found, rows = read("2025-03")
    assert found == 6
    assert [row.line for row in rows] == [None] * 26
    assert len({row.account.code for row in rows}) == 26

    # The limit is the statement's: for a month of a thousand lines the
    # one statement that names `journal_line` holds a LIMIT of 6, and run
    # again it returns one row for each account and no more.
    _raw_lines(books, "2025-04", 1_000)
    with CaptureQueriesContext(connection) as captured:
        body = _ledger(client, association_id, "2025-04")
    assert body["complete"] is False
    # What was captured is read before the next request, which empties it.
    (statement,) = [
        entry["sql"]
        for entry in captured.captured_queries
        if "journal_line" in entry["sql"]
    ]
    assert figures(body) == figures(_trial_balance(client, association_id, "2025-04"))
    assert "LIMIT 6" in statement
    set_company(world.company.id)
    again = run_sql(statement)
    assert len(again) == 26
    assert {row[14] for row in again} == {6}
    assert all(value is None for row in again for value in row[15:])
    found, rows = read("2025-04")
    assert found == 6
    assert [row.line for row in rows] == [None] * 26
