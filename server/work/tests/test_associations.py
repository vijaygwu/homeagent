"""The association in view (docs/specs/u1-the-association-in-view.md, U1-1
to U1-6): the reading for the list of the associations and the reading for
the header of one. What waits, where the books stand and what the cash
accounts closed with are each held to rows built by commands, to the board
and to the trial balance.

The books are dated in 2025 and the tests run on a later day, so an answer
that read the day's date would differ from what is written out here.
"""

import datetime
import re
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import ROLES, World, table_counts, table_rows
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, staff_actor
from ledger.api import MAX_SAFE_CENTS
from ledger.balances import account_balances
from ledger.models import Account
from ledger.tests.banking import transfer
from ledger.tests.books import books_of, new_association, new_books
from ledger.tests.closing import close, january_books
from ledger.tests.documents import new_vendor, pay
from ledger.tests.payments import approve, new_bill, pay_bill
from tenancy.context import set_company
from tenancy.models import Association
from work import api as work_api
from work import items as work_items
from work.tests.support import (
    MISSING,
    banked_books,
    board,
    quiet_statement,
    reconciled_statement,
    square,
)

LIST = "/api/work/associations"

# The six fields of the header's reading, and the ten of a row of the list.
HEADER_FIELDS = {"id", "name", "kind", "unit_count", "closed_through", "open_from"}
LIST_FIELDS = HEADER_FIELDS | {
    "state",
    "waiting",
    "operating_cash_cents",
    "reserve_cash_cents",
}


def _header_url(association_id: Any) -> str:
    return f"{LIST}/{association_id}"


def listed(client: ApiClient) -> list[dict[str, Any]]:
    """The list, which must answer 200 with its one key."""
    response = client.get(LIST)
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == {"items"}
    items: list[dict[str, Any]] = body["items"]
    return items


def row_of(items: list[dict[str, Any]], association_id: UUID) -> dict[str, Any]:
    """The list's one row for an association."""
    (found,) = [item for item in items if item["id"] == str(association_id)]
    row: dict[str, Any] = found
    return row


def header(client: ApiClient, association_id: UUID) -> dict[str, Any]:
    """The header's reading, which must answer 200."""
    response = client.get(_header_url(association_id))
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    return body


def _two_closed_months(world: World) -> tuple[UUID, UUID]:
    """Books whose January and February 2025 are closed, with an open bill,
    two approved ones and no packet. In January the operating account
    takes in an assessment and in February another, of which 6,000 cents
    are moved to the reserve account, so that each of the two cash
    accounts closes February with another figure than January. Returns the
    association and one of its two approved bills."""
    admin = world.admin
    # January: 100,000 and 200,000 of opening cash, an assessment of 30,000
    # paid, and an invoice of 4,000 that stays open.
    books, unit_id = january_books(world)
    pay(admin, unit_id, "2025-02-10", 30_000)
    transfer(admin, books, "2025-02-20", 6_000)
    close(admin, books.association_id, "2025-01")
    close(admin, books.association_id, "2025-02")
    vendor_id = new_vendor(admin)
    approved = [
        new_bill(admin, books, vendor_id, 2_000 + number, "2025-03-11")
        for number in range(2)
    ]
    for bill_id in approved:
        approve(world.actors["manager"], bill_id, "2025-03-12")
    return books.association_id, approved[0]


def _five_more(world: World) -> dict[str, UUID]:
    """The associations of U1-1, beside the fixture's two: one with no
    books; one with no books and a pending proposal; one with books and no
    closed month; one with two closed months; and one with a bank statement
    of an open month that is not reconciled."""
    admin = world.admin
    bare = new_association(admin, "Aspen Court")
    proposed_for = new_association(admin, "Zinnia Row")
    world.propose(
        "create_unit",
        {
            "association_id": str(proposed_for),
            "label": "1",
            "street": "1 Zinnia Row",
            "city": "Springfield",
            "postal_code": "00000",
        },
    )
    unclosed = new_books(admin, operating=70_000, reserve=10_000).association_id
    busy, _ = _two_closed_months(world)
    banked, accounts = banked_books(world, "operating_cash")
    quiet_statement(admin, accounts["operating_cash"], "operating_cash")
    return {
        "bare": bare,
        "proposed_for": proposed_for,
        "unclosed": unclosed,
        "busy": busy,
        "banked": banked.association_id,
    }


@pytest.mark.django_db
def test_the_list_holds_every_association_once_with_how_it_stands(
    world: World,
) -> None:
    """protects=U1-1: the list of the associations says, for every
    association of the company once and by name and then id, what it is,
    how many things wait there and where its books stand;
    fails_when=an association is missing or listed twice, the order is not
    by name and then id, a row has a field more or less than the ten, its
    name, kind, state or number of units differs from what `GET
    /api/associations` gives, `waiting` is not the number of its work
    items, or a month is wrong or is not null where there is none;
    no_claim=one company; the cash figures are held by the test of U1-3,
    and each kind of work item to its rows by the tests of the work.
    """
    first, second = world.company.association_ids
    made = _five_more(world)

    items = listed(world.client("read_only"))

    # Every association of the company once, by name and then id.
    set_company(world.company.id)
    expected_order = [
        str(association_id)
        for association_id in Association.objects.order_by("name", "id").values_list(
            "id", flat=True
        )
    ]
    assert [item["id"] for item in items] == expected_order
    assert len(expected_order) == len(set(expected_order)) == 7
    names = [item["name"] for item in items]
    assert names == sorted(names)
    assert names[:3] == ["Alder Association 1", "Alder Association 2", "Aspen Court"]
    assert names[-1] == "Zinnia Row"
    for item in items:
        assert set(item) == LIST_FIELDS, item["name"]

    # What an association is: as the associations' own endpoint gives it.
    plain = world.client("read_only").get("/api/associations", {"limit": 200}).json()
    assert plain["next_cursor"] is None
    known = ("id", "name", "kind", "state", "unit_count")
    assert [{name: item[name] for name in known} for item in items] == [
        {name: item[name] for name in known} for item in plain["items"]
    ]
    assert row_of(items, first)["unit_count"] == 1
    assert row_of(items, made["bare"])["unit_count"] == 0

    def shown(association_id: UUID) -> tuple[int, str | None, str | None]:
        row = row_of(items, association_id)
        return row["waiting"], row["closed_through"], row["open_from"]

    # The fixture's two: books whose months are all open; and books whose
    # January is closed, with its packet made.
    assert shown(first) == (0, None, "2025-01")
    assert shown(second) == (0, "2025-01", "2025-02")
    # No books: neither month.
    assert shown(made["bare"]) == (0, None, None)
    # No books and a pending proposal: it waits, and has no month.
    assert shown(made["proposed_for"]) == (1, None, None)
    # Books and no closed month.
    assert shown(made["unclosed"]) == (0, None, "2025-01")
    # Two closed months: an open bill, two approved ones and the packet of
    # February that is not made.
    assert shown(made["busy"]) == (4, "2025-02", "2025-03")
    # A statement of an open month that is not reconciled.
    assert shown(made["banked"]) == (1, None, "2025-01")


@pytest.mark.django_db
def test_the_list_and_the_header_read_the_rule_the_board_reads(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=U1-2 and rule 2: what waits and where the books stand have
    one rule, so that the list, the header of an association and the board
    never say different things of one association;
    fails_when=for an association of the company the list's `waiting` or
    `closed_through` differs from the board's, the header's reading gives
    it another one of its six fields than the list, or the list, the
    header or the board does not follow when the one function that finds a
    month is replaced;
    no_claim=the associations of U1-1 in one company; the function is
    replaced by one that finds no month, and what the real one finds is
    held by the test of U1-1.
    """
    first, second = world.company.association_ids
    made = _five_more(world)
    client = world.client("accountant")

    items = listed(client)
    squares = board(client, scope="all")
    assert len(items) == len(squares["items"]) == 7
    for item in items:
        association_id = UUID(item["id"])
        on_board = square(squares, association_id)
        assert item["waiting"] == on_board["waiting"], item["name"]
        assert item["closed_through"] == on_board["closed_through"], item["name"]
        # The header's six fields are the list's.
        shown = header(client, association_id)
        assert set(shown) == HEADER_FIELDS
        assert shown == {name: item[name] for name in HEADER_FIELDS}, item["name"]
    assert {item["waiting"] for item in items} == {0, 1, 4}
    assert row_of(items, made["busy"])["closed_through"] == "2025-02"

    # One rule, in one place: with the function that finds a month of each
    # association replaced by one that finds none, all three follow.
    monkeypatch.setattr(work_items, "_one_month_each", lambda periods, order: {})
    without = listed(client)
    assert {(item["closed_through"], item["open_from"]) for item in without} == {
        (None, None)
    }
    for association_id in (first, second, made["busy"]):
        shown = header(client, association_id)
        assert (shown["closed_through"], shown["open_from"]) == (None, None)
    squares_without = board(client, scope="all")["items"]
    assert {item["closed_through"] for item in squares_without} == {None}


def _cash(client: ApiClient, association_id: UUID) -> tuple[int | None, int | None]:
    row = row_of(listed(client), association_id)
    return row["operating_cash_cents"], row["reserve_cash_cents"]


def _closing_on_trial_balance(
    client: ApiClient, association_id: UUID, period: str
) -> dict[str, int]:
    """Each account's closing balance on the trial balance of a month,
    signed, positive for a debit, by the account's code."""
    response = client.get(
        f"/api/associations/{association_id}/trial-balance", {"period": period}
    )
    assert response.status_code == 200, response.content
    return {
        account["code"]: account["closing_debit_cents"]
        - account["closing_credit_cents"]
        for fund in response.json()["funds"]
        for account in fund["accounts"]
    }


def _summed_from_the_journal(association_id: UUID, as_of: str) -> dict[str, int]:
    """Each account's balance as of a day, summed from the journal, by the
    account's code."""
    balances = account_balances(association_id, datetime.date.fromisoformat(as_of))
    return {
        code: balances[account_id]
        for account_id, code in Account.objects.filter(
            association_id=association_id
        ).values_list("id", "code")
    }


@pytest.mark.django_db
def test_cash_is_what_the_latest_closed_month_closed_with(world: World) -> None:
    """protects=U1-3: the two cash figures of a row are what the fund's
    cash accounts closed the month `closed_through` with, as the close
    stored them: the figures the trial balance of that month closes with,
    which do not move while a later month is worked;
    fails_when=a figure differs from the closing balance of account 1000
    or 1500 on the trial balance of the latest closed month or from the
    journal's sum as of that month's last day, is the month before's,
    moves with a payment dated in the open month after, is not the later
    month's once that is closed, is null for an account that closed with
    nothing, or is not null with no closed month;
    no_claim=one association with two closed months and then three; the
    stored balances are held to the journal by the tests of the close.
    """
    admin = world.admin
    first, second = world.company.association_ids
    busy, approved_bill = _two_closed_months(world)
    client = world.client("manager")

    # February's figures, which are not January's.
    february = _closing_on_trial_balance(client, busy, "2025-02")
    january = _closing_on_trial_balance(client, busy, "2025-01")
    assert (february["1000"], february["1500"]) == (154_000, 206_000)
    assert (january["1000"], january["1500"]) == (130_000, 200_000)
    assert _cash(client, busy) == (154_000, 206_000)
    set_company(world.company.id)
    summed = _summed_from_the_journal(busy, "2025-02-28")
    assert (summed["1000"], summed["1500"]) == (154_000, 206_000)

    # A payment dated in the open March takes 2,000 out of the operating
    # account in the journal, and leaves the figures as they were.
    pay_bill(admin, approved_bill, "2025-03-15", 2_000)
    set_company(world.company.id)
    assert _summed_from_the_journal(busy, "2025-03-31")["1000"] == 152_000
    assert _cash(client, busy) == (154_000, 206_000)

    # Once March is closed they are March's.
    close(admin, busy, "2025-03")
    march = _closing_on_trial_balance(client, busy, "2025-03")
    assert (march["1000"], march["1500"]) == (152_000, 206_000)
    assert _cash(client, busy) == (152_000, 206_000)
    assert row_of(listed(client), busy)["closed_through"] == "2025-03"

    # An account that holds nothing at the close reads 0 and not null: the
    # reserve account of books opened with operating cash alone, and the
    # operating account of the fixture's second association, whose closed
    # January holds 300 cents of interest in the reserve account.
    plain = new_books(admin, operating=50_000)
    close(admin, plain.association_id, "2025-01")
    assert _cash(client, plain.association_id) == (50_000, 0)
    assert _cash(client, second) == (0, 300)

    # With no closed month both are null: books whose months are all open,
    # and an association with no books.
    assert _cash(client, first) == (None, None)
    assert _cash(client, new_association(admin)) == (None, None)


@pytest.mark.django_db
def test_the_list_answers_500_for_a_cash_figure_too_large(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=U1-3: the list refuses to answer with a cash figure a
    browser would not read exactly: 500 `{"detail": "figure too large"}`;
    fails_when=a figure whose size is one cent above 2^53 - 1 is sent, as
    a debit or as a credit, or a figure of exactly that size is refused;
    no_claim=no command records such a balance, so the function that reads
    the stored rows is replaced, as the trial balance's test replaces its
    own.
    """
    client = world.client("admin")
    second = world.company.association_ids[1]
    set_company(world.company.id)
    closed_january = books_of(second).periods["2025-01"].id

    def stored(operating: int, reserve: int) -> None:
        monkeypatch.setattr(
            work_api,
            "closing_cash",
            lambda period_ids: {
                closed_january: {"operating": operating, "reserve": reserve}
            },
        )

    # Exactly the largest figure, on each side: sent.
    stored(MAX_SAFE_CENTS, -MAX_SAFE_CENTS)
    assert _cash(client, second) == (MAX_SAFE_CENTS, -MAX_SAFE_CENTS)

    # One cent more, as a debit and as a credit, in either account.
    for operating, reserve in (
        (MAX_SAFE_CENTS + 1, 0),
        (0, MAX_SAFE_CENTS + 1),
        (-MAX_SAFE_CENTS - 1, 0),
        (0, -MAX_SAFE_CENTS - 1),
    ):
        stored(operating, reserve)
        response = client.get(LIST)
        assert response.status_code == 500, (operating, reserve)
        assert response.json() == {"detail": "figure too large"}


@pytest.mark.django_db
def test_the_headers_reading_answers_one_association_of_the_company(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=U1-4: the header of an association is given that
    association's name, kind, number of units and where its books stand,
    and nothing of an association that is not the company's;
    fails_when=one of the six fields is missing, wrong or joined by
    another, an association of another company or an id of nothing answers
    anything but 404 `{"detail": "not found"}`, or an id that is no id
    answers anything but 422;
    no_claim=the associations of U1-1; the fence is what keeps another
    company's association out, and no query here filters by company.
    """
    first, second = world.company.association_ids
    made = _five_more(world)
    client = world.client("read_only")
    set_company(world.company.id)
    busy_name = Association.objects.values_list("name", flat=True).get(pk=made["busy"])

    assert header(client, first) == {
        "id": str(first),
        "name": "Alder Association 1",
        "kind": "hoa",
        "unit_count": 1,
        "closed_through": None,
        "open_from": "2025-01",
    }
    assert header(client, second) == {
        "id": str(second),
        "name": "Alder Association 2",
        "kind": "condo",
        "unit_count": 1,
        "closed_through": "2025-01",
        "open_from": "2025-02",
    }
    assert header(client, made["bare"]) == {
        "id": str(made["bare"]),
        "name": "Aspen Court",
        "kind": "hoa",
        "unit_count": 0,
        "closed_through": None,
        "open_from": None,
    }
    assert header(client, made["proposed_for"])["name"] == "Zinnia Row"
    assert header(client, made["busy"]) == {
        "id": str(made["busy"]),
        "name": busy_name,
        "kind": "hoa",
        "unit_count": 1,
        "closed_through": "2025-02",
        "open_from": "2025-03",
    }

    # Another company's association, and an id of nothing.
    for association_id in (two_companies.b.association_ids[0], MISSING):
        response = client.get(_header_url(association_id))
        assert response.status_code == 404, association_id
        assert response.json() == {"detail": "not found"}
    # An id that is no id.
    for text in ("assoc-001", "1", f"{first}x"):
        assert client.get(_header_url(text)).status_code == 422, text
    assert client.post(_header_url(first), {}).status_code == 405
    assert client.post(LIST, {}).status_code == 405


@pytest.mark.django_db
def test_the_two_readings_need_a_session_and_answer_every_role(
    world: World, api_client: ApiClient
) -> None:
    """protects=U1-5: nobody reads the associations without signing in,
    and every staff role may read both readings, `read_only` too;
    fails_when=either reading answers anything but 401 with no session, or
    anything but 200 to one of the four roles;
    no_claim=the fixture's company; an owner's session is refused by
    `test_sessions_do_not_cross`, which walks every operation of the
    schema.
    """
    association_id = world.association_id
    for path in (LIST, _header_url(association_id)):
        response = api_client.get(path)
        assert response.status_code == 401, path
        assert response.json() == {"detail": "Unauthorized"}

    for role in ROLES:
        client = world.client(role)
        assert [item["name"] for item in listed(client)] == [
            "Alder Association 1",
            "Alder Association 2",
        ], role
        assert header(client, association_id)["name"] == "Alder Association 1", role


@pytest.mark.django_db
def test_another_companys_association_is_in_no_list(
    two_companies: TwoCompanies,
) -> None:
    """protects=U1-5: a staff member sees the associations of their own
    company and nothing of another's, in the list and in the header;
    fails_when=the list holds another company's association or counts its
    work, or the header's reading answers for it;
    no_claim=two companies, the second with one open bill more than the
    first; the fence is what keeps them apart.
    """
    a, b = two_companies.a, two_companies.b
    # Company B gains an open bill on its first association.
    set_company(b.id)
    new_bill(
        staff_actor(b.admin_id),
        books_of(b.association_ids[0]),
        b.vendor_id,
        9_900,
        "2025-03-10",
    )
    set_company(None)

    as_a = ApiClient()
    assert as_a.login(a.admin_email).status_code == 200
    shown = listed(as_a)
    assert [item["id"] for item in shown] == [
        str(association_id) for association_id in a.association_ids
    ]
    assert [item["name"] for item in shown] == [
        "Alder Association 1",
        "Alder Association 2",
    ]
    assert [item["waiting"] for item in shown] == [0, 0]
    assert as_a.get(_header_url(b.association_ids[0])).status_code == 404

    # Company B sees its own, the bill among them.
    as_b = ApiClient()
    assert as_b.login(b.admin_email).status_code == 200
    shown = listed(as_b)
    assert [item["name"] for item in shown] == [
        "Birch Association 1",
        "Birch Association 2",
    ]
    assert [item["waiting"] for item in shown] == [1, 0]
    assert as_b.get(_header_url(a.association_ids[0])).status_code == 404
    assert header(as_b, b.association_ids[0])["name"] == "Birch Association 1"


def _queries(client: ApiClient, path: str) -> list[str]:
    """The statements one request runs."""
    with CaptureQueriesContext(connection) as captured:
        response = client.get(path)
    assert response.status_code == 200, response.content
    return [entry["sql"] for entry in captured.captured_queries]


@pytest.mark.django_db
def test_reading_the_associations_changes_nothing(world: World) -> None:
    """protects=U1-5 and rule 1: the two readings read; neither writes a
    row or an audit entry, and neither takes a lock;
    fails_when=a request to either runs a statement that changes a row
    other than the session's or that locks a row, or a fenced table holds
    another row afterwards;
    no_claim=the fixture's company with the associations of U1-1 and one
    reconciled statement of an open month more, so that every kind's rows
    and the stored balances are read.
    """
    made = _five_more(world)
    books, accounts = banked_books(world, "operating_cash")
    reconciled_statement(world.admin, accounts["operating_cash"], "operating_cash")
    client = world.client("admin")
    set_company(world.company.id)
    counts = table_counts()
    rows = table_rows()
    entries = AuditEntry.objects.count()

    statements: list[str] = []
    for path in (
        LIST,
        _header_url(world.association_id),
        _header_url(made["busy"]),
        _header_url(made["bare"]),
        _header_url(books.association_id),
    ):
        statements += _queries(client, path)

    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    written = [sql for sql in statements if sql.lstrip().upper().startswith(changing)]
    # The session is the only thing a read may touch.
    assert all("django_session" in sql for sql in written), written
    assert not any("FOR UPDATE" in sql or "FOR NO KEY" in sql for sql in statements)
    assert not any("FOR SHARE" in sql or "FOR KEY SHARE" in sql for sql in statements)
    set_company(world.company.id)
    assert table_counts() == counts
    assert table_rows() == rows
    assert AuditEntry.objects.count() == entries


# A statement that reads the bank's figures of one statement's month.
FIGURES = "WITH cash AS"
# A statement that reads one month of each association: `book_months` sends
# two of them.
MONTHS = 'SELECT DISTINCT ON ("ledger_period"."association_id")'


@pytest.mark.django_db
def test_the_list_asks_no_more_with_more_associations(world: World) -> None:
    """protects=U1-6 and work rule 6: the list asks the database the same
    number of times with 3 associations without books as with 30, and the
    bank's figures are read once for each reconciled statement of an open
    month and for no other;
    fails_when=the list runs a statement for each association, reads the
    months of the books more than once, reads the invoice inbox, whose
    emails belong to no association, reads the bank's figures for a
    statement that is not reconciled or whose month is closed, reads them
    more or less than once for a reconciled statement of an open month, or
    runs another statement more with three such statements than with none;
    no_claim=the number is compared, not pinned. The company with none
    holds one statement of an open month that is not reconciled: with no
    statement of an open month at all, one statement fewer is sent, the
    one that reads the reconciliations, as for the board.
    """
    admin = world.admin
    client = world.client("admin")

    for _ in range(3):
        new_association(admin)
    with_three = _queries(client, LIST)
    for _ in range(27):
        new_association(admin)
    with_thirty = _queries(client, LIST)
    assert len(listed(client)) == 32
    assert len(with_thirty) == len(with_three)
    # The fixture's one statement is reconciled and of a closed month: its
    # figures are not read.
    assert not any(FIGURES in sql for sql in with_thirty)
    # No item of no association is counted: an invoice email belongs to
    # none, and the list does not read the inbox.
    assert not any('"inbound_email"' in sql for sql in with_thirty)
    # The months are read once, for the list and for what waits alike: one
    # statement for the earliest open month of every association and one
    # for the latest closed.
    assert len([sql for sql in with_thirty if MONTHS in sql]) == 2

    # A statement of an open month that is not reconciled: no figures.
    _, unreconciled = banked_books(world, "operating_cash")
    quiet_statement(admin, unreconciled["operating_cash"], "operating_cash")
    with_none = _queries(client, LIST)
    assert not any(FIGURES in sql for sql in with_none)

    # Three reconciled statements of open months, in two associations: the
    # figures are read three times, once for each, and nothing else is
    # asked that was not asked before.
    _, both = banked_books(world, "operating_cash", "reserve_cash")
    reconciled_statement(admin, both["operating_cash"], "operating_cash")
    reconciled_statement(admin, both["reserve_cash"], "reserve_cash")
    _, one = banked_books(world, "operating_cash")
    reconciled_statement(admin, one["operating_cash"], "operating_cash")
    with_reconciled = _queries(client, LIST)
    assert len([sql for sql in with_reconciled if FIGURES in sql]) == 3
    assert len(with_reconciled) == len(with_none) + 3


# The three tables the header's reading is made of, as a statement names
# one: `ledger_period` is the months' table.
_NAMED = re.compile(r'"(association|unit|ledger_period)"')


@pytest.mark.django_db
def test_the_headers_reading_asks_three_statements_of_the_association(
    world: World,
) -> None:
    """protects=U1-6: the header's reading asks little, whatever the
    company holds: at most three statements name the association, its
    units or its months, and none reads the bank, a bill or a proposal;
    fails_when=more than three statements name `association`, `unit` or
    `ledger_period`, for an association with books or for one without, the
    number grows with the company's associations, or the reading reads
    the bank's figures;
    no_claim=the fixture's company with the associations of U1-1 and 20
    more without books; the statements of the session are not counted.
    """
    made = _five_more(world)
    books, accounts = banked_books(world, "operating_cash")
    reconciled_statement(world.admin, accounts["operating_cash"], "operating_cash")
    client = world.client("admin")

    def asked() -> dict[str, list[str]]:
        return {
            "two closed months": _queries(client, _header_url(made["busy"])),
            "no books": _queries(client, _header_url(made["bare"])),
            "a reconciled statement": _queries(
                client, _header_url(books.association_id)
            ),
        }

    before = asked()
    for _ in range(20):
        new_association(world.admin)
    after = asked()

    for name, statements in after.items():
        named = [sql for sql in statements if _NAMED.search(sql)]
        assert 1 <= len(named) <= 3, (name, named)
        assert len(statements) == len(before[name]), name
        assert not any(FIGURES in sql for sql in statements), name
        for table in ("vendor_bill", "proposal", "bank_statement", "period_balance"):
            assert not any(f'"{table}"' in sql for sql in statements), (name, table)
