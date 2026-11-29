"""The lines of one account in one month
(docs/specs/u2-bills-and-trial-balance.md, U2-5 to U2-7 and the entries'
part of U2-8): what stands behind an account's debits and credits on the
trial balance, and who may read the three new readings.
"""

import base64
import datetime
import json
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.actor import Actor
from actions.models import Agent
from actions.tests.world import ROLES, World, table_counts
from conftest import ApiClient, TwoCompanies, executed, run_command
from ledger import api as ledger_api
from ledger.api import MAX_SAFE_CENTS, EntryLineRow
from ledger.models import JournalLine
from ledger.tests.books import (
    Books,
    books_of,
    insert_entry,
    insert_line,
    new_association,
    new_books,
)
from ledger.tests.documents import bill_payload, invoice_payload, new_vendor
from ledger.tests.payments import approve, new_bill, pay_bill, pay_payload
from ledger.tests.year_end import close_year, ready_to_close
from tenancy.context import set_company
from tenancy.models import Unit, Vendor

MISSING = UUID("01960000-0000-7000-8000-00000000dead")
# An id after every id the database gives a line.
LARGEST = UUID("ffffffff-ffff-7fff-bfff-ffffffffffff")
NOT_FOUND = {"detail": "not found"}
TOO_LARGE = {"detail": "figure too large"}
CHANGING = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
ITEM_FIELDS = {
    "id",
    "entry_date",
    "memo",
    "unit_label",
    "vendor_name",
    "debit_cents",
    "credit_cents",
    "posted_by",
}


def _url(association_id: UUID | str, code: str) -> str:
    return f"/api/associations/{association_id}/accounts/{code}/entries"


def _page(
    client: ApiClient, association_id: UUID, code: str, period: str, **query: Any
) -> dict[str, Any]:
    response = client.get(_url(association_id, code), {"period": period, **query})
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == {"items", "next_cursor"}
    for item in body["items"]:
        assert set(item) == ITEM_FIELDS
    return body


def _entries(
    client: ApiClient, association_id: UUID, code: str, period: str, limit: int = 50
) -> list[dict[str, Any]]:
    """Every line the endpoint gives an account for a month, all its pages
    together."""
    items: list[dict[str, Any]] = []
    cursor: str | None = None
    for _ in range(1_000):
        query: dict[str, Any] = {"limit": limit}
        if cursor is not None:
            query["cursor"] = cursor
        body = _page(client, association_id, code, period, **query)
        assert len(body["items"]) <= limit
        items += body["items"]
        cursor = body["next_cursor"]
        if cursor is None:
            return items
        # A cursor follows a full page and no other.
        assert len(body["items"]) == limit
    raise AssertionError("the entries did not end")


def _trial_balance(
    client: ApiClient, association_id: UUID, period: str
) -> dict[str, tuple[int, int]]:
    """(debits, credits) of every account of the chart for a month, by
    account code, as the trial balance gives them."""
    response = client.get(
        f"/api/associations/{association_id}/trial-balance", {"period": period}
    )
    assert response.status_code == 200, response.content
    return {
        account["code"]: (account["debit_cents"], account["credit_cents"])
        for fund in response.json()["funds"]
        for account in fund["accounts"]
    }


def _cursor(value: Any) -> str:
    """A cursor as the endpoint writes one: unpadded base64url of compact
    JSON."""
    raw = json.dumps(value, separators=(",", ":"))
    return base64.urlsafe_b64encode(raw.encode()).rstrip(b"=").decode()


def _post(
    actor: Actor,
    books: Books,
    entry_date: str,
    memo: str,
    debit: str,
    credit: str,
    cents: int,
) -> str:
    """Post a general entry of two lines with a memo of its own, which must
    succeed, and return the entry's id."""
    entry_id: str = executed(
        "post_journal_entry",
        books.entry(
            (debit, "debit", cents),
            (credit, "credit", cents),
            entry_date=entry_date,
            memo=memo,
        ),
        actor,
    )["entry_id"]
    return entry_id


# --- U2-5: the entries of a month add up to the trial balance ------------------------


@pytest.mark.django_db
def test_an_accounts_entries_add_up_to_its_row_of_the_trial_balance(
    world: World,
) -> None:
    """protects=U2-5: what an account opens to is what stands behind its
    month: the debits of its entries add up to its Debits on the trial
    balance of that month and the credits to its Credits, for every account
    of the chart, because both read one rule for when a line is in a month;
    fails_when=for any account, in a closed month, in an open month or in
    the January that holds the entry closing a fiscal year, the debits or
    the credits of all pages differ from the trial balance's; an entry
    dated the day before the month's first day or the day after its last is
    listed in the month; or one dated on its first or its last day is not;
    no_claim=one association with two fiscal years of periods and a few
    entries in five of its months; the trial balance is the endpoint's own,
    whose figures its own tests hold.
    """
    admin = world.admin
    year = ready_to_close(world)
    association_id = year.association_id
    close_year(admin, association_id)
    # 2026 is open. February gets entries on its first and its last day,
    # an assessment, a payment by the owner, and a bill that is approved
    # and paid; the days beside it get one entry each. The books are read
    # again, for the periods the new year added.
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
    client = world.client("read_only")

    months = {
        "2025-03": "closed",
        "2025-12": "closed",
        "2026-01": "open",
        "2026-02": "open",
        "2026-03": "open",
    }
    moved: dict[str, int] = {}
    for period in months:
        balance = _trial_balance(client, association_id, period)
        assert len(balance) == 26
        for code, (debits, credits) in balance.items():
            # Two lines to a page, so that most accounts take several.
            lines = _entries(client, association_id, code, period, limit=2)
            assert sum(line["debit_cents"] for line in lines) == debits, (period, code)
            assert sum(line["credit_cents"] for line in lines) == credits, (
                period,
                code,
            )
            for line in lines:
                assert line["entry_date"][:7] == period, (period, code)
                assert 0 in (line["debit_cents"], line["credit_cents"])
                assert line["debit_cents"] + line["credit_cents"] > 0
            moved[period] = moved.get(period, 0) + len(lines)
    # Every month has lines to show, so that no sum is of nothing.
    assert all(count > 0 for count in moved.values()), moved

    # January 2026 holds the entry that closed 2025: its lines are listed,
    # as the trial balance counts them.
    january = _entries(client, association_id, "3000", "2026-01")
    assert [(line["entry_date"], line["memo"]) for line in january] == [
        ("2026-01-01", "Close of fiscal year 2025-01")
    ]
    assert _trial_balance(client, association_id, "2026-01")["3000"] == (
        january[0]["debit_cents"],
        january[0]["credit_cents"],
    )
    assert january[0]["credit_cents"] == 41_900

    # The days at the edges of February, on operating cash.
    def memos(period: str) -> list[str]:
        return [
            line["memo"] for line in _entries(client, association_id, "1000", period)
        ]

    february = memos("2026-02")
    assert february[0] == "The first of February"
    assert "The last of February" in february
    assert "The day before February" not in february
    assert "The day after February" not in february
    assert memos("2026-01") == ["The day before February"]
    assert memos("2026-03") == ["The day after February"]
    # December 2025 ends with the plumbing invoice dated its last day.
    december = _entries(client, association_id, "6200", "2025-12")
    assert [line["entry_date"] for line in december] == ["2025-12-31"]


# --- U2-6: an entry's fields ---------------------------------------------------------


@pytest.mark.django_db
def test_an_entry_names_its_unit_or_its_vendor_and_who_posted_it(
    world: World,
) -> None:
    """protects=U2-6 and work rule 2: a line of an account says its day,
    what it was, which unit or vendor it is for, its debit or its credit,
    and who posted it, by the name the audit log gives that actor;
    fails_when=the lines are not oldest first by day and then id, a line of
    the receivables account lacks its unit's label or names a vendor, a
    line of a payables account lacks its vendor's name or names a unit, a
    line of cash names either, both of `debit_cents` and `credit_cents`
    are above zero, or `posted_by` differs from the `actor_label` that `GET
    /api/audit` gives the audit entry of the command that posted the line,
    for a staff member, for the system or for an agent;
    no_claim=six commands in one month of one association; the agent pays
    at Auto within a cap set by the test.
    """
    admin = world.admin
    accountant = world.actors["accountant"]
    system = Actor.system(world.company.id)
    books = new_books(admin, operating=100_000, reserve=50_000)
    association_id = books.association_id
    unit_id = world.fresh_unit(association_id)
    vendor_id = new_vendor(admin)
    # A later day is posted first, so that the order of the ids is not the
    # order of the days.
    late = run_command(
        "post_journal_entry",
        books.entry(
            ("expense_plumbing", "debit", 300),
            ("operating_cash", "credit", 300),
            entry_date="2025-03-20",
            memo="Posted first, dated later",
        ),
        accountant,
    )
    billed = run_command(
        "bill_assessment",
        bill_payload(unit_id, "2025-03", "2025-03-01", 30_000, 0),
        system,
    )
    invoiced = run_command(
        "record_vendor_invoice",
        invoice_payload(
            books, vendor_id, "expense_plumbing", "2025-03-05", 700, "PL-700"
        ),
        admin,
    )
    assert invoiced.result is not None
    bill_id = UUID(invoiced.result["bill_id"])
    approve(world.actors["manager"], bill_id, "2025-03-06")
    # The agent pays at Auto, within its cap.
    scope = {"association_id": str(association_id), "command_name": "pay_vendor_bill"}
    executed("set_autonomy_level", {**scope, "level": "auto"}, admin)
    executed("set_spend_cap", {**scope, "cap_cents": 1_000}, admin)
    paid = run_command(
        "pay_vendor_bill",
        pay_payload(bill_id, "2025-03-10", 700, method="ach", reference="ACH-700"),
        world.agent,
    )
    # Two more on the 10th, so that one day holds three lines of cash.
    same_day = [
        run_command(
            "post_journal_entry",
            books.entry(
                ("expense_plumbing", "debit", cents),
                ("operating_cash", "credit", cents),
                entry_date="2025-03-10",
                memo=f"Same day {cents}",
            ),
            accountant,
        )
        for cents in (11, 12)
    ]
    commands = [late, billed, invoiced, paid, *same_day]
    assert [outcome.outcome for outcome in commands] == ["executed"] * 6

    # The lines each command wrote, by the id of its entry, and what the
    # audit log calls the actor of each command.
    def lines_of(outcome: Any) -> set[str]:
        return {
            str(line_id)
            for line_id in JournalLine.objects.filter(
                entry_id=outcome.result["entry_id"]
            ).values_list("id", flat=True)
        }

    written = {str(outcome.audit_id): lines_of(outcome) for outcome in commands}
    unit_label = Unit.objects.get(pk=unit_id).label
    vendor_name = Vendor.objects.get(pk=vendor_id).name
    agent_name = Agent.objects.get(pk=world.company.agent_id).name
    client = world.client("read_only")
    audit = client.get(
        "/api/audit", {"association_id": str(association_id), "limit": 200}
    )
    assert audit.status_code == 200
    assert audit.json()["next_cursor"] is None
    labels = {item["id"]: item["actor_label"] for item in audit.json()["items"]}
    posted_by = {
        line_id: labels[audit_id]
        for audit_id, line_ids in written.items()
        for line_id in line_ids
    }
    assert {labels[str(outcome.audit_id)] for outcome in commands} == {
        world.emails["accountant"],
        "system",
        world.emails["admin"],
        agent_name,
    }

    def listed(code: str) -> list[dict[str, Any]]:
        lines = _entries(client, association_id, code, "2025-03")
        # Oldest first by day, and within a day by id.
        keys = [(line["entry_date"], UUID(line["id"])) for line in lines]
        assert keys == sorted(keys), code
        for line in lines:
            assert line["posted_by"] == posted_by[line["id"]], line["memo"]
            assert 0 in (line["debit_cents"], line["credit_cents"])
        return lines

    def shown(lines: list[dict[str, Any]]) -> list[tuple[Any, ...]]:
        return [
            (
                line["entry_date"],
                line["memo"],
                line["unit_label"],
                line["vendor_name"],
                line["debit_cents"],
                line["credit_cents"],
                line["posted_by"],
            )
            for line in lines
        ]

    # Receivables: the assessment, for its unit, posted by the system.
    assert shown(listed("1200")) == [
        ("2025-03-01", "Assessment 2025-03", unit_label, None, 30_000, 0, "system"),
    ]
    # Payables: the invoice and its payment, each for the vendor.
    assert shown(listed("2000")) == [
        (
            "2025-03-05",
            "Invoice PL-700",
            None,
            vendor_name,
            0,
            700,
            world.emails["admin"],
        ),
        (
            "2025-03-10",
            "Payment of invoice PL-700",
            None,
            vendor_name,
            700,
            0,
            agent_name,
        ),
    ]
    # Cash: the payment and the two entries of the 10th in the order they
    # were written, and then the entry that was posted first.
    by_accountant = world.emails["accountant"]
    assert shown(listed("1000")) == [
        ("2025-03-10", "Payment of invoice PL-700", None, None, 0, 700, agent_name),
        ("2025-03-10", "Same day 11", None, None, 0, 11, by_accountant),
        ("2025-03-10", "Same day 12", None, None, 0, 12, by_accountant),
        ("2025-03-20", "Posted first, dated later", None, None, 0, 300, by_accountant),
    ]
    # The opening entry, in January, by the staff member who set the
    # ledger up.
    assert shown(_entries(client, association_id, "1000", "2025-01")) == [
        (
            "2025-01-01",
            "Opening balances",
            None,
            None,
            100_000,
            0,
            world.emails["admin"],
        ),
    ]


# --- U2-7: paging, and who may read ---------------------------------------------------


@pytest.mark.django_db
def test_entries_are_paged_and_fenced(
    world: World,
    two_companies: TwoCompanies,
    api_client: ApiClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=U2-7: the entries of an account come a page at a time with
    no line twice or missing, to any staff member of the company and to
    nobody else, and never with an amount a browser would misread;
    fails_when=seven lines at two to a page are not four pages, a page
    repeats or skips a line, a cursor follows the last page or is missing
    after another, the endpoint answers without a session or refuses a
    role, answers for another company's association, for one with no
    ledger, for a month with no period or for a code that is no account,
    accepts a code, a month, a cursor or a limit that is not well formed,
    or sends an amount above the largest a browser reads exactly;
    no_claim=one account of one association; no command records an amount
    above the limit, so the function that reads the page's rows is
    replaced.
    """
    admin = world.admin
    books = new_books(admin, operating=100_000)
    association_id = books.association_id
    # Seven lines of operating cash in March, on three days, posted so
    # that the order of the ids is not the order of the days.
    days = ("10", "10", "10", "20", "20", "05", "05")
    for number, day in enumerate(days):
        _post(
            admin,
            books,
            f"2025-03-{day}",
            f"Line {number}",
            "expense_plumbing",
            "operating_cash",
            100 + number,
        )
    expected = ["Line 5", "Line 6", "Line 0", "Line 1", "Line 2", "Line 3", "Line 4"]
    url = _url(association_id, "1000")
    march = {"period": "2025-03"}

    response = api_client.get(url, march)
    assert response.status_code == 401
    assert response.json() == {"detail": "Unauthorized"}
    for role in ROLES:
        lines = _entries(world.client(role), association_id, "1000", "2025-03")
        assert [line["memo"] for line in lines] == expected, role

    client = world.client("read_only")
    pages = []
    cursor: str | None = None
    while True:
        query: dict[str, Any] = {"limit": 2}
        if cursor is not None:
            query["cursor"] = cursor
        body = _page(client, association_id, "1000", "2025-03", **query)
        pages.append(body)
        assert len(pages) <= 4
        cursor = body["next_cursor"]
        if cursor is None:
            break
    assert [len(body["items"]) for body in pages] == [2, 2, 2, 1]
    assert [body["next_cursor"] is None for body in pages] == [
        False,
        False,
        False,
        True,
    ]
    assert [item["memo"] for body in pages for item in body["items"]] == expected
    # A full last page has no cursor: no empty page follows it.
    for limit, count in ((1, 7), (3, 3), (7, 1), (8, 1), (200, 1)):
        seen: list[str] = []
        cursor = None
        for _ in range(count):
            query = {"limit": limit}
            if cursor is not None:
                query["cursor"] = cursor
            body = _page(client, association_id, "1000", "2025-03", **query)
            seen += [item["memo"] for item in body["items"]]
            cursor = body["next_cursor"]
        assert cursor is None and seen == expected, limit
    # A cursor of the right form is a place in the list: what is after it
    # follows, whether or not a line is there.
    last = pages[-1]["items"][-1]
    after = _page(
        client,
        association_id,
        "1000",
        "2025-03",
        cursor=_cursor([last["entry_date"], last["id"]]),
    )
    assert after == {"items": [], "next_cursor": None}
    start = _page(
        client,
        association_id,
        "1000",
        "2025-03",
        cursor=_cursor(["2025-03-10", str(LARGEST)]),
    )
    assert [item["memo"] for item in start["items"]] == ["Line 3", "Line 4"]

    # Not found: another company's association, which has a ledger of its
    # own, one with no ledger, one that does not exist, a month the ledger
    # has no period for, and a code that is no account of the chart.
    set_company(world.company.id)
    no_ledger = new_association(admin)
    for other in (two_companies.b.association_ids[0], no_ledger, MISSING):
        for query in (march, {**march, "limit": 1}):
            response = client.get(_url(other, "1000"), query)
            assert response.status_code == 404, other
            assert response.json() == NOT_FOUND
    for period in ("2030-01", "2026-01", "2024-12"):
        response = client.get(url, {"period": period})
        assert response.status_code == 404, period
        assert response.json() == NOT_FOUND
    response = client.get(_url(association_id, "9999"), march)
    assert response.status_code == 404
    assert response.json() == NOT_FOUND

    # Not well formed.
    for code in ("12", "abcde", "10000", "100a", "1000.0", "١٠٠٠"):
        response = client.get(_url(association_id, code), march)
        assert response.status_code == 422, code
    for period in ("2025-13", "1999-12", "2025-1", "2025-03-01", "", "x"):
        response = client.get(url, {"period": period})
        assert response.status_code == 422, period
    assert client.get(url).status_code == 422
    for query in (
        {"limit": 0},
        {"limit": 201},
        {"limit": -1},
        {"limit": "ten"},
        {"cursor": "not-a-cursor"},
        {"cursor": "%%%"},
        {"cursor": _cursor(["not-a-date", str(MISSING)])},
        {"cursor": _cursor(["2025-03-10", "not-an-id"])},
        {"cursor": _cursor(["2025-03-10"])},
        {"cursor": _cursor({"entry_date": "2025-03-10"})},
        {"cursor": _cursor([20250310, str(MISSING)])},
    ):
        response = client.get(url, {**march, **query})
        assert response.status_code == 422, query
    assert client.get(_url("not-an-id", "1000"), march).status_code == 422

    # An amount above the largest a browser reads exactly is not sent.
    def row(amount_cents: int) -> EntryLineRow:
        return EntryLineRow(
            id=MISSING,
            entry_date=datetime.date(2025, 3, 10),
            memo="Too large",
            unit_label=None,
            vendor_name=None,
            amount_cents=amount_cents,
            actor_type="system",
            actor_id=None,
        )

    rows = [row(MAX_SAFE_CENTS), row(-MAX_SAFE_CENTS)]
    monkeypatch.setattr(ledger_api, "entry_line_rows", lambda *args: rows)
    body = _page(client, association_id, "1000", "2025-03")
    assert [(item["debit_cents"], item["credit_cents"]) for item in body["items"]] == [
        (9007199254740991, 0),
        (0, 9007199254740991),
    ]
    for amount_cents in (MAX_SAFE_CENTS + 1, -MAX_SAFE_CENTS - 1):
        rows[:] = [row(5), row(amount_cents)]
        response = client.get(url, march)
        assert response.status_code == 500, amount_cents
        assert response.json() == TOO_LARGE
    # The figures are those of the page: the row past it, which only says
    # that another page exists, is not sent and is not looked at.
    body = _page(client, association_id, "1000", "2025-03", limit=1)
    assert [item["debit_cents"] for item in body["items"]] == [5]
    assert body["next_cursor"] is not None


@pytest.mark.django_db
def test_the_summary_and_the_cash_need_a_session_and_a_ledger_of_the_company(
    world: World, books: Books, two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """protects=U2-7: the bills' summary and the cash are read by any staff
    member of the company and by nobody else;
    fails_when=either answers without a session, refuses a role, answers
    for another company's association, for one with no ledger or for one
    that does not exist, or accepts an id that is no id; or the cash
    accepts a day that is missing or is not written YYYY-MM-DD;
    no_claim=the fixture's association, whose one bill is paid.
    """
    association_id = books.association_id

    def summary(target: UUID | str) -> str:
        return f"/api/associations/{target}/bills/summary"

    def cash(target: UUID | str) -> str:
        return f"/api/associations/{target}/cash"

    day = {"on": "2025-03-10"}
    for url, query in ((summary(association_id), None), (cash(association_id), day)):
        response = api_client.get(url, query)
        assert response.status_code == 401, url
        assert response.json() == {"detail": "Unauthorized"}

    for role in ROLES:
        client = world.client(role)
        response = client.get(summary(association_id))
        assert response.status_code == 200, role
        assert response.json()["waiting"] == {"count": 0, "amount_cents": 0}
        response = client.get(cash(association_id), day)
        assert response.status_code == 200, role
        assert [
            account["account"]["code"] for account in response.json()["accounts"]
        ] == ["1000", "1500"]

    client = world.client("read_only")
    set_company(world.company.id)
    no_ledger = new_association(world.admin)
    # Company B's first association has a ledger and a bill of its own.
    for other in (two_companies.b.association_ids[0], no_ledger, MISSING):
        for url, query in ((summary(other), None), (cash(other), day)):
            response = client.get(url, query)
            assert response.status_code == 404, url
            assert response.json() == NOT_FOUND

    assert client.get(summary("not-an-id")).status_code == 422
    assert client.get(cash("not-an-id"), day).status_code == 422
    # The day: missing, and written otherwise than YYYY-MM-DD.
    assert client.get(cash(association_id)).status_code == 422
    for on in (
        "",
        "2025-3-10",
        "03/10/2025",
        "2025-02-30",
        "2025-13-01",
        "20250310",
        "2025-03-10T00:00:00",
        "1741564800",
        "today",
    ):
        response = client.get(cash(association_id), {"on": on})
        assert response.status_code == 422, on
    # Any day that is one is answered, whether or not the ledger has a
    # month for it.
    for on in ("1999-12-31", "2025-02-28", "2099-01-01"):
        assert client.get(cash(association_id), {"on": on}).status_code == 200, on


# --- U2-8: nothing is written, and the statements are counted ------------------------


@pytest.mark.django_db
def test_entries_change_nothing_and_read_the_journal_once(world: World) -> None:
    """protects=U2-8: reading an account's entries writes nothing, reads no
    audit entry and no date of today, and reads the journal once however
    long the month and however large the page;
    fails_when=a read inserts, updates or deletes anything but the session,
    a table's row count moves, a statement names `audit_entry` or
    `CURRENT_DATE`, the journal is read more than once, the number of
    statements grows with the lines of the month or of the page, or the
    address accepts a POST;
    no_claim=a month of ten lines and then of a thousand, posted by the
    same two actors, the staff member who set the ledger up and the system,
    whose lines are written by raw SQL in balanced pairs; how long the
    statement takes is not measured here.
    """
    books = new_books(world.admin, operating=100_000)
    association_id = books.association_id
    client = world.client("read_only")
    set_company(world.company.id)

    def pairs(count: int) -> None:
        """`count` entries of two lines each, one of them on operating
        cash, dated in January after the opening entry."""
        for number in range(count):
            entry_id = insert_entry(books, f"2025-01-{number % 27 + 2:02d}", 2)
            insert_line(books, entry_id, 1, "expense_plumbing", 10)
            insert_line(books, entry_id, 2, "operating_cash", -10)

    def statements(**query: Any) -> list[str]:
        with CaptureQueriesContext(connection) as captured:
            _page(client, association_id, "1000", "2025-01", **query)
        every = [entry["sql"] for entry in captured.captured_queries]
        written = [sql for sql in every if sql.lstrip().upper().startswith(CHANGING)]
        # The session is the only thing a read may touch.
        assert all("django_session" in sql for sql in written), written
        for sql in every:
            assert "audit_entry" not in sql, sql
            assert "current_date" not in sql.lower(), sql
        return every

    def reading_lines(every: list[str]) -> list[str]:
        return [sql for sql in every if "journal_line" in sql]

    # The opening entry's line and nine more: ten lines of cash in January.
    pairs(9)
    counts = table_counts()
    few = statements()
    assert len(_page(client, association_id, "1000", "2025-01")["items"]) == 10
    assert len(reading_lines(few)) == 1
    two = statements(limit=2)
    assert len(reading_lines(two)) == 1
    assert len(two) == len(few)
    set_company(world.company.id)
    assert table_counts() == counts

    # A thousand lines: the same statements, for a page of two and of fifty.
    pairs(990)
    counts = table_counts()
    for query in ({}, {"limit": 2}, {"limit": 50}, {"limit": 200}):
        many = statements(**query)
        assert len(reading_lines(many)) == 1, query
        assert len(many) == len(few), query
    lines = _entries(client, association_id, "1000", "2025-01", limit=200)
    assert len(lines) == 1_000
    assert {line["posted_by"] for line in lines} == {world.emails["admin"], "system"}
    assert sum(line["credit_cents"] for line in lines) == 9_990

    set_company(world.company.id)
    assert table_counts() == counts
    assert client.post(_url(association_id, "1000"), {}).status_code == 405
