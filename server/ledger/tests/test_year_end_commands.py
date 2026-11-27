"""`open_next_year` and `close_fiscal_year`, in process and over HTTP, and
the one refusal `close_period` gained (L9-1, L9-2, L9-4 to L9-7, L9-9 and
L9-10 of docs/specs/m1-9-year-end.md): what each stores, what each refuses,
who may call it, and what an agent may do with it.

Every test ends with `year_end_problems` reporting nothing for every
association of the company: see `no_year_end_is_wrong`. Two calls at the
same time are in test_year_end_real_commit.py, the table itself in
test_year_end_tables.py, and the statements in test_year_end_statements.py.
"""

import calendar
import datetime
from collections.abc import Iterator
from typing import Any
from uuid import UUID, uuid4

import pytest

from actions.execute import autonomy_level
from actions.models import Proposal
from actions.registry import registered_commands
from actions.tests.world import (
    ROLES,
    World,
    audit_entry_of,
    post_command,
    table_counts,
)
from audit.models import AuditEntry
from conftest import ApiClient, executed, run_command
from ledger.checks import year_end_problems
from ledger.models import (
    Account,
    FiscalYearClose,
    JournalEntry,
    JournalLine,
    Period,
)
from ledger.tests.books import (
    Books,
    books_of,
    journal,
    new_association,
    new_books,
    run_sql,
)
from ledger.tests.closing import close, close_payload, period_rows, stored_balances
from ledger.tests.documents import bill, document_rows, invoice
from ledger.tests.reporting import (
    assert_statements_tie,
    fund_of,
    general_entry,
    position_rows,
    statement,
)
from ledger.tests.year_end import (
    ONE_YEAR_CLOSING_LINES,
    ONE_YEAR_NET,
    books_from,
    close_months,
    close_year,
    close_year_payload,
    entry_lines,
    months,
    one_year,
    open_payload,
    open_year,
    periods_of,
    ready_to_close,
    stored_year,
    year_end_entries,
    year_rows,
)
from tenancy.context import set_company
from tenancy.models import Association

MISSING = "01960000-0000-7000-8000-00000000dead"


@pytest.fixture(autouse=True)
def no_year_end_is_wrong(world: World) -> Iterator[None]:
    """L9-12: `year_end_problems` reports nothing after the fixture, and at
    the end of every test of this module, for every association of the
    company."""
    associations = list(Association.objects.values_list("id", flat=True))
    assert len(associations) == 2
    # The fixture's one closed year, on its second association.
    assert FiscalYearClose.objects.count() == 1
    for association_id in associations:
        assert year_end_problems(association_id) == []
    yield
    set_company(world.company.id)
    for association_id in Association.objects.values_list("id", flat=True):
        assert year_end_problems(association_id) == [], association_id


@pytest.fixture
def clients(world: World) -> dict[str, ApiClient]:
    """One signed-in client per staff role."""
    return {role: world.client(role) for role in ROLES}


def _state(association_id: UUID) -> tuple[Any, ...]:
    """Everything a refused call must leave as it was: the journal, the
    documents and the periods of an association, every closed year of the
    company, and the row counts of every table."""
    counts = table_counts()
    del counts["audit_entry"]
    return (
        journal(association_id),
        document_rows(association_id),
        period_rows(association_id),
        year_rows(),
        counts,
    )


def _refused(
    world: World,
    clients: dict[str, ApiClient],
    command: str,
    payload: dict[str, Any],
    code: str,
    status: int = 409,
    role: str = "admin",
) -> None:
    """`command`, called by the staff member with `role`, ends
    `rejected_invalid` with `code`, in process and over HTTP with `status`,
    and each time writes one audit entry and nothing else."""
    counts = table_counts()
    outcome = run_command(command, payload, world.actors[role])
    assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", code), outcome
    assert audit_entry_of(outcome).error_code == code
    response = post_command(clients[role], command, payload)
    assert response.status_code == status, response.content
    body = response.json()
    assert (body["outcome"], body["error_code"]) == ("rejected_invalid", code)
    set_company(world.company.id)
    assert table_counts() == {**counts, "audit_entry": counts["audit_entry"] + 2}


def _month_days(first: str, count: int) -> list[tuple[str, datetime.date, str]]:
    """`count` consecutive open months from `first` as `period_rows` gives
    them, each with the last day the calendar gives it, worked out here."""
    rows = []
    for label in months(first, count):
        year, month = int(label[:4]), int(label[5:])
        last = datetime.date(year, month, calendar.monthrange(year, month)[1])
        rows.append((label, last, "open"))
    return rows


def _closable(world: World, interest: int = 300) -> Books:
    """A new association with a ledger for 2025 whose reserve fund earned
    `interest` cents in March, with 2026 opened and all twelve months of
    2025 closed: its fiscal year 2025-01 can be closed."""
    books = new_books(world.admin)
    general_entry(
        world.admin,
        books,
        "2025-03-10",
        "reserve_cash",
        "reserve_interest_income",
        interest,
    )
    open_year(world.admin, books.association_id, "2026-01")
    close_months(world.admin, books.association_id, "2025-01", 12)
    return books_of(books.association_id)


# --- L9-1: opening months ------------------------------------------------------


@pytest.mark.django_db
def test_open_next_year_adds_twelve_months(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=a ledger gets the twelve months after its last, each with
    the right days;
    fails_when=a month is missing, doubled or has the wrong last day;
    no_claim=one association.
    """
    books = new_books(world.admin, operating=50_000)
    association_id = books.association_id
    twelve = _month_days("2025-01", 12)
    assert periods_of(association_id) == twelve
    before = journal(association_id), document_rows(association_id)
    counts = table_counts()

    outcome = run_command("open_next_year", open_payload(association_id), world.admin)
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    assert outcome.result is not None
    assert set(outcome.result) == {"first_period_id", "periods_created"}
    assert outcome.result["periods_created"] == 12
    # 24 periods: the twelve of 2025 as they were, and the twelve of 2026,
    # open, each from the first to the last day of its month.
    after = periods_of(association_id)
    assert after == twelve + _month_days("2026-01", 12)
    assert [last.day for _, last, _ in after[12:]] == [
        31,
        28,
        31,
        30,
        31,
        30,
        31,
        31,
        30,
        31,
        30,
        31,
    ]
    first = Period.objects.get(pk=outcome.result["first_period_id"])
    assert (first.association_id, first.first_day, first.status) == (
        association_id,
        datetime.date(2026, 1, 1),
        "open",
    )
    assert (first.closed_at, first.closed_by_type, first.closed_by_id) == (
        None,
        None,
        None,
    )
    # Twelve periods, one stored result and one audit entry, and nothing in
    # the books.
    assert table_counts() == {
        **counts,
        "ledger_period": counts["ledger_period"] + 12,
        "command_result": counts["command_result"] + 1,
        "audit_entry": counts["audit_entry"] + 1,
    }
    assert (journal(association_id), document_rows(association_id)) == before
    entry = audit_entry_of(outcome)
    assert (entry.command_name, entry.outcome, entry.association_id) == (
        "open_next_year",
        "executed",
        association_id,
    )
    # An entry dated in the new year posts: the month is there and open.
    general_entry(world.admin, books, "2026-02-28", "expense_pool", "operating_cash", 1)

    # In a ledger set up from 2027-01, the months opened with 2028-01
    # include a February of 29 days. Over HTTP, as the accountant.
    leap = books_from(world.admin, 1, "2027-01")
    response = post_command(
        clients["accountant"],
        "open_next_year",
        open_payload(leap.association_id, "2028-01"),
    )
    assert response.status_code == 200, response.content
    body = response.json()
    assert body["outcome"] == "executed" and body["result"]["periods_created"] == 12
    set_company(world.company.id)
    leap_periods = periods_of(leap.association_id)
    assert leap_periods == _month_days("2027-01", 24)
    assert leap_periods[13] == ("2028-02", datetime.date(2028, 2, 29), "open")
    assert leap_periods[1] == ("2027-02", datetime.date(2027, 2, 28), "open")

    # On the first ledger a second call, with 2027-01, ends `executed` only
    # once twelve of its 24 months are closed: with all 24 open and with 13
    # open it is refused, and with exactly twelve open it is carried out.
    third_year = open_payload(association_id, "2027-01")
    _refused(world, clients, "open_next_year", third_year, "too_many_open")
    close_months(world.admin, association_id, "2025-01", 11)
    assert (
        sum(1 for _, _, status in periods_of(association_id) if status == "open") == 13
    )
    _refused(world, clients, "open_next_year", third_year, "too_many_open")
    close(world.admin, association_id, "2025-12")
    assert (
        sum(1 for _, _, status in periods_of(association_id) if status == "open") == 12
    )
    result = executed("open_next_year", third_year, world.actors["accountant"])
    assert result["periods_created"] == 12
    all_36 = periods_of(association_id)
    assert [label for label, _, _ in all_36] == months("2025-01", 36)
    assert all_36[24:] == _month_days("2027-01", 12)
    assert [status for _, _, status in all_36] == ["closed"] * 12 + ["open"] * 24


# --- L9-2: what an opening refuses, and who may open -----------------------------


@pytest.mark.django_db
def test_open_next_year_refusals(world: World, clients: dict[str, ApiClient]) -> None:
    """protects=months are opened only next in line and never more than 24
    at once;
    fails_when=a refused call adds a month, or a gap or a 25th open month
    is accepted;
    no_claim=one association per case.
    """
    books = new_books(world.admin, operating=50_000)
    association_id = books.association_id
    no_ledger = new_association(world.admin)
    before = _state(association_id)

    # An association with no ledger.
    _refused(world, clients, "open_next_year", open_payload(no_ledger), "not_set_up")
    # A month that is not the month after the ledger's last: one that
    # leaves a gap, and one the ledger already has.
    for first_period in ("2026-02", "2025-12", "2025-01", "2027-01"):
        _refused(
            world,
            clients,
            "open_next_year",
            open_payload(association_id, first_period),
            "not_next",
        )
    # A month after 2099-01, which would leave no room for all twelve, and
    # one that is no month.
    for first_period in ("2099-02", "2100-01", "2026-13", "2026"):
        _refused(
            world,
            clients,
            "open_next_year",
            open_payload(association_id, first_period),
            "validation_error",
            422,
        )
    # An association that does not exist.
    _refused(
        world,
        clients,
        "open_next_year",
        {"association_id": MISSING, "first_period": "2026-01"},
        "not_found",
        404,
    )
    assert _state(association_id) == before
    assert len(periods_of(association_id)) == 12

    # 2026-01 is the next month: it is opened, and given a second time,
    # under a new idempotency key, it is no longer the next.
    open_year(world.admin, association_id, "2026-01")
    opened = _state(association_id)
    _refused(world, clients, "open_next_year", open_payload(association_id), "not_next")
    # Thirteen months open: the next twelve would make 25.
    close_months(world.admin, association_id, "2025-01", 11)
    thirteen_open = _state(association_id)
    assert thirteen_open != opened
    _refused(
        world,
        clients,
        "open_next_year",
        open_payload(association_id, "2027-01"),
        "too_many_open",
    )
    assert _state(association_id) == thirteen_open
    assert len(periods_of(association_id)) == 24

    # A replayed call returns the stored result and adds nothing.
    other = new_books(world.admin)
    key = uuid4().hex
    first = run_command(
        "open_next_year", open_payload(other.association_id), world.admin, key
    )
    assert (first.outcome, first.replayed) == ("executed", False), first
    stored = _state(other.association_id)
    audits = AuditEntry.objects.count()
    again = run_command(
        "open_next_year", open_payload(other.association_id), world.admin, key
    )
    assert (again.outcome, again.replayed, again.result, again.audit_id) == (
        "executed",
        True,
        first.result,
        first.audit_id,
    )
    assert _state(other.association_id) == stored
    assert AuditEntry.objects.count() == audits


@pytest.mark.django_db
def test_open_next_year_roles(world: World, clients: dict[str, ApiClient]) -> None:
    """`open_next_year` ends `executed` for an admin and for an accountant,
    and `denied_permission` for a manager and a read-only user, in process
    and with 403 over HTTP; and an agent's call ends `proposed` at the
    default level and `executed` at the level `auto`, as a close of a month
    does."""
    command = registered_commands()["open_next_year"]
    assert command.agent_may_execute is True and command.moves_money is False
    wrong = []
    for role in ROLES:
        allowed = role in ("admin", "accountant")
        books = new_books(world.admin)
        before = _state(books.association_id)
        outcome = run_command(
            "open_next_year", open_payload(books.association_id), world.actors[role]
        )
        expected: tuple[str, str | None] = (
            ("executed", None) if allowed else ("denied_permission", "forbidden")
        )
        if (outcome.outcome, outcome.error_code) != expected:
            wrong.append((role, outcome.outcome, outcome.error_code))
        # Over HTTP, on books of its own.
        http_books = new_books(world.admin)
        response = post_command(
            clients[role], "open_next_year", open_payload(http_books.association_id)
        )
        set_company(world.company.id)
        if response.status_code != (200 if allowed else 403):
            wrong.append((role, "http", response.status_code))
        for association_id in (books.association_id, http_books.association_id):
            assert len(periods_of(association_id)) == (24 if allowed else 12), role
        if not allowed:
            assert response.json()["outcome"] == "denied_permission"
            assert _state(books.association_id)[:4] == before[:4]
    assert wrong == []

    # An agent: proposed at the default level, with no month added; and
    # carried out at `auto`, which `set_autonomy_level` accepts for it.
    books = new_books(world.admin)
    association_id = books.association_id
    assert autonomy_level(association_id, "open_next_year") == "suggest"
    proposed = run_command("open_next_year", open_payload(association_id), world.agent)
    assert proposed.outcome == "proposed", proposed
    assert len(periods_of(association_id)) == 12
    executed(
        "set_autonomy_level",
        {
            "association_id": str(association_id),
            "command_name": "open_next_year",
            "level": "auto",
        },
        world.admin,
    )
    carried_out = run_command(
        "open_next_year", open_payload(association_id), world.agent
    )
    assert (carried_out.outcome, carried_out.error_code) == ("executed", None)
    assert periods_of(association_id) == _month_days("2025-01", 24)


# --- L9-4: what closing a year posts and stores ----------------------------------


@pytest.mark.django_db
def test_close_fiscal_year_carries_results(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=a year's revenue less expenses lands in each fund's
    balance, dated the first day of the next year;
    fails_when=an account is left with a balance, a fund's lines do not
    balance, or the result is in the wrong fund;
    no_claim=hand-built books of one year.
    """
    year = ready_to_close(world)
    books, association_id = year.books, year.association_id
    # The next year's entries are already in the books, as they are in
    # life: January 2026 is billed, and an invoice is dated in it. Neither
    # is any part of 2025.
    bill(world.admin, year.unit_id, "2026-01", "2026-01-01", 30_000, 6_000)
    invoice(
        world.admin,
        books,
        year.landscaper_id,
        "expense_landscaping",
        "2026-01-15",
        1_000,
    )
    stored_before = journal(association_id)
    documents = document_rows(association_id)
    counts = table_counts()

    outcome = run_command(
        "close_fiscal_year", close_year_payload(association_id), world.admin
    )
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    result = outcome.result
    assert result is not None
    assert set(result) == {"fiscal_year_close_id", "closing_entry_id", "funds"}
    # Each fund's revenue less its expenses of the year.
    assert result["funds"] == [
        {"code": "operating", "net_cents": 41_900},
        {"code": "reserve", "net_cents": 9_800},
    ]
    assert {fund["code"]: fund["net_cents"] for fund in result["funds"]} == (
        ONE_YEAR_NET
    )

    # The entry: dated the first day of the next fiscal year, of the kind
    # `year_end`, by the caller, through this command.
    entry = JournalEntry.objects.get(pk=result["closing_entry_id"])
    assert (
        entry.association_id,
        entry.entry_date,
        entry.kind,
        entry.memo,
        entry.command_name,
        entry.actor_type,
        entry.actor_id,
        entry.reverses_entry_id,
    ) == (
        association_id,
        datetime.date(2026, 1, 1),
        "year_end",
        "Close of fiscal year 2025-01",
        "close_fiscal_year",
        "staff",
        world.staff_ids["admin"],
        None,
    )
    assert entry.period_id == books_of(association_id).periods["2026-01"].id
    assert entry.request_id == audit_entry_of(outcome).request_id
    # One line for each revenue and expense account with a balance and one
    # for each fund's balance account, in account code order.
    lines = entry_lines(entry.id)
    assert lines == ONE_YEAR_CLOSING_LINES
    assert entry.line_count == len(lines) == 9
    assert [code for code, _, _ in lines] == sorted(code for code, _, _ in lines)
    # Every revenue and expense account's lines dated on or before
    # 2025-12-31, together with its lines in the entry, add up to zero.
    accounts = Account.objects.filter(association_id=association_id)
    in_entry = {role: cents for _, role, cents in lines}
    for account in accounts.filter(type__in=("revenue", "expense")):
        through_december = sum(
            JournalLine.objects.filter(
                account_id=account.id, entry__entry_date__lte="2025-12-31"
            ).values_list("amount_cents", flat=True)
        )
        assert through_december + in_entry.get(account.role, 0) == 0, account.role
    # Each fund's lines in the entry add up to zero.
    for fund_code in ("operating", "reserve"):
        assert (
            sum(
                JournalLine.objects.filter(
                    entry_id=entry.id, fund__code=fund_code
                ).values_list("amount_cents", flat=True)
            )
            == 0
        ), fund_code
    # The lines on the fund balance accounts are the two results, credits.
    assert in_entry["operating_fund_balance"] == -ONE_YEAR_NET["operating"]
    assert in_entry["reserve_fund_balance"] == -ONE_YEAR_NET["reserve"]
    # January 2026's own revenue and expense are still in their accounts.
    assert in_entry["expense_landscaping"] == -4_000

    # The row: the caller, the year's first month and its last day.
    row = stored_year(result["fiscal_year_close_id"])
    assert (
        row.company_id,
        row.association_id,
        row.first_month,
        row.last_day,
        row.closing_entry_id,
        row.closed_by_type,
        row.closed_by_id,
    ) == (
        world.company.id,
        association_id,
        datetime.date(2025, 1, 1),
        datetime.date(2025, 12, 31),
        entry.id,
        "staff",
        world.staff_ids["admin"],
    )
    # One entry of nine lines, one row, one stored result and one audit
    # entry, and nothing else: no document, no period and no stored balance
    # changed.
    assert table_counts() == {
        **counts,
        "journal_entry": counts["journal_entry"] + 1,
        "journal_line": counts["journal_line"] + 9,
        "ledger_fiscal_year_close": counts["ledger_fiscal_year_close"] + 1,
        "command_result": counts["command_result"] + 1,
        "audit_entry": counts["audit_entry"] + 1,
    }
    entries_before, lines_before = stored_before
    entries_after, lines_after = journal(association_id)
    assert [row for row in entries_after if row[0] != entry.id] == entries_before
    assert [row for row in lines_after if row[4] != entry.id] == lines_before
    assert document_rows(association_id) == documents
    assert_statements_tie(association_id, every_month=True)

    # Over HTTP, as the accountant, on books of their own.
    other = _closable(world, interest=450)
    response = post_command(
        clients["accountant"],
        "close_fiscal_year",
        close_year_payload(other.association_id),
    )
    assert response.status_code == 200, response.content
    body = response.json()
    assert body["outcome"] == "executed"
    assert body["result"]["funds"] == [
        {"code": "operating", "net_cents": 0},
        {"code": "reserve", "net_cents": 450},
    ]
    set_company(world.company.id)
    assert entry_lines(body["result"]["closing_entry_id"]) == [
        ("3500", "reserve_fund_balance", -450),
        ("4600", "reserve_interest_income", 450),
    ]
    closed = stored_year(body["result"]["fiscal_year_close_id"])
    assert (closed.closed_by_type, closed.closed_by_id) == (
        "staff",
        world.staff_ids["accountant"],
    )


# --- L9-5: a loss, a fund with nothing, and a year with nothing -------------------


@pytest.mark.django_db
def test_close_fiscal_year_loss_and_empty(world: World) -> None:
    """protects=a loss lowers the fund balance and an empty year closes
    with no entry;
    fails_when=a sign is turned, or an empty entry is posted;
    no_claim=hand-built books.
    """
    admin = world.admin
    # A loss in the operating fund, and nothing at all in the reserve fund:
    # 900 spent on the pool, and nothing earned.
    loss = new_books(admin, operating=10_000, reserve=20_000)
    general_entry(admin, loss, "2025-04-10", "expense_pool", "operating_cash", 900)
    open_year(admin, loss.association_id)
    close_months(admin, loss.association_id, "2025-01", 12)
    result = close_year(admin, loss.association_id)
    # A negative result, and a zero for the fund with nothing to close.
    assert result["funds"] == [
        {"code": "operating", "net_cents": -900},
        {"code": "reserve", "net_cents": 0},
    ]
    # The loss is a debit on the operating fund's balance account, and the
    # reserve fund has no line.
    assert entry_lines(result["closing_entry_id"]) == [
        ("3000", "operating_fund_balance", 900),
        ("6110", "expense_pool", -900),
    ]
    sheet = statement("balance sheet", loss.association_id, "2026-01")
    assert position_rows(sheet)["3000"] == 10_000 - 900
    assert position_rows(sheet)["3500"] == 20_000
    for fund in sheet["funds"]:
        assert fund["fund_balance"]["prior_years_net_cents"] == 0

    # A fund that spent exactly what it earned has its revenue and expense
    # lines and no line on its balance account; its result is zero.
    even = new_books(admin, reserve=5_000)
    general_entry(
        admin, even, "2025-02-01", "reserve_cash", "reserve_interest_income", 700
    )
    general_entry(admin, even, "2025-08-01", "expense_painting", "reserve_cash", 700)
    open_year(admin, even.association_id)
    close_months(admin, even.association_id, "2025-01", 12)
    result = close_year(admin, even.association_id)
    assert result["funds"] == [
        {"code": "operating", "net_cents": 0},
        {"code": "reserve", "net_cents": 0},
    ]
    assert entry_lines(result["closing_entry_id"]) == [
        ("4600", "reserve_interest_income", 700),
        ("7200", "expense_painting", -700),
    ]

    # A year with nothing in either fund: the opening entry and a general
    # entry between cash and a fund balance, which earn and spend nothing.
    empty = new_books(admin, operating=10_000, reserve=20_000)
    general_entry(
        admin, empty, "2025-06-30", "operating_fund_balance", "operating_cash", 250
    )
    open_year(admin, empty.association_id)
    close_months(admin, empty.association_id, "2025-01", 12)
    stored = journal(empty.association_id)
    counts = table_counts()
    outcome = run_command(
        "close_fiscal_year", close_year_payload(empty.association_id), admin
    )
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    assert outcome.result is not None
    assert outcome.result["closing_entry_id"] is None
    assert outcome.result["funds"] == [
        {"code": "operating", "net_cents": 0},
        {"code": "reserve", "net_cents": 0},
    ]
    # No entry is posted, and the row is stored with no closing entry.
    assert journal(empty.association_id) == stored
    assert year_end_entries(empty.association_id) == []
    row = stored_year(outcome.result["fiscal_year_close_id"])
    assert (row.first_month, row.last_day, row.closing_entry_id) == (
        datetime.date(2025, 1, 1),
        datetime.date(2025, 12, 31),
        None,
    )
    assert table_counts() == {
        **counts,
        "ledger_fiscal_year_close": counts["ledger_fiscal_year_close"] + 1,
        "command_result": counts["command_result"] + 1,
        "audit_entry": counts["audit_entry"] + 1,
    }
    # The year is closed all the same: January 2026 closes, and a second
    # close of the year is refused.
    close(admin, empty.association_id, "2026-01")
    again = run_command(
        "close_fiscal_year", close_year_payload(empty.association_id), admin
    )
    assert (again.outcome, again.error_code) == (
        "rejected_invalid",
        "year_already_closed",
    )


# --- L9-6: what closing a year refuses --------------------------------------------


@pytest.mark.django_db
def test_close_fiscal_year_refusals(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=a year closes only when it is over, its months are locked
    and the next year is open;
    fails_when=a refused call posts or stores anything, or a year closes
    out of order;
    no_claim=one association per case.
    """
    admin = world.admin
    year = one_year(world)
    association_id = year.association_id
    no_ledger = new_association(admin)
    before = _state(association_id)

    def refused(payload: dict[str, Any], code: str, status: int = 409) -> None:
        _refused(world, clients, "close_fiscal_year", payload, code, status)

    # An association with no ledger.
    refused(close_year_payload(no_ledger), "not_set_up")
    # A year that does not start in the association's first month.
    refused(close_year_payload(association_id, "2025-02"), "not_fiscal_year_start")
    refused(close_year_payload(association_id, "2024-12"), "not_fiscal_year_start")
    # A year the books do not reach the end of, and one they begin after.
    refused(close_year_payload(association_id, "2026-01"), "no_period")
    refused(close_year_payload(association_id, "2024-01"), "no_period")
    # A year with every month open, and no next year: the open months are
    # found first.
    refused(close_year_payload(association_id), "year_open")
    # A year that is no month, and an association that does not exist.
    refused(close_year_payload(association_id, "2025"), "validation_error", 422)
    refused({"association_id": MISSING, "fiscal_year": "2025-01"}, "not_found", 404)
    assert _state(association_id) == before

    # With December alone open the year is still open.
    close_months(admin, association_id, "2025-01", 11)
    eleven_closed = _state(association_id)
    refused(close_year_payload(association_id), "year_open")
    # With all twelve months closed and 2026 not opened, the entry would
    # have no month to be dated in.
    close(admin, association_id, "2025-12")
    twelve_closed = _state(association_id)
    assert twelve_closed != eleven_closed
    refused(close_year_payload(association_id), "next_year_not_open")
    assert _state(association_id) == twelve_closed
    assert year_end_entries(association_id) == []
    assert not FiscalYearClose.objects.filter(association_id=association_id).exists()

    # With 2026 opened the year closes. The same call under the same key is
    # a replay: it returns the stored result and posts nothing.
    open_year(admin, association_id, "2026-01")
    # 2026 itself cannot be closed yet: its months are open.
    refused(close_year_payload(association_id, "2026-01"), "year_open")
    key = uuid4().hex
    first = run_command(
        "close_fiscal_year", close_year_payload(association_id), admin, key
    )
    assert (first.outcome, first.replayed) == ("executed", False), first
    closed = _state(association_id)
    audits = AuditEntry.objects.count()
    again = run_command(
        "close_fiscal_year", close_year_payload(association_id), admin, key
    )
    assert (again.outcome, again.replayed, again.result, again.audit_id) == (
        "executed",
        True,
        first.result,
        first.audit_id,
    )
    assert _state(association_id) == closed
    assert AuditEntry.objects.count() == audits
    # Another year under the same key is another call.
    other = run_command(
        "close_fiscal_year", close_year_payload(association_id, "2026-01"), admin, key
    )
    assert (other.outcome, other.error_code) == (
        "rejected_invalid",
        "key_reuse_mismatch",
    )
    # Under a new key the year is already closed, in process and over HTTP.
    refused(close_year_payload(association_id), "year_already_closed")
    assert _state(association_id) == closed
    assert len(year_end_entries(association_id)) == 1
    assert FiscalYearClose.objects.filter(association_id=association_id).count() == 1


# --- L9-7: who may close a year ---------------------------------------------------


@pytest.mark.django_db
def test_close_fiscal_year_roles(world: World, clients: dict[str, ApiClient]) -> None:
    """`close_fiscal_year` ends `executed` for an admin and for an
    accountant, and `denied_permission` for a manager and a read-only user,
    in process and with 403 over HTTP. A denied call writes nothing but its
    audit entry."""
    wrong = []
    for role in ROLES:
        allowed = role in ("admin", "accountant")
        for over_http in (False, True):
            books = _closable(world)
            payload = close_year_payload(books.association_id)
            before = _state(books.association_id)
            if over_http:
                response = post_command(clients[role], "close_fiscal_year", payload)
                set_company(world.company.id)
                if response.status_code != (200 if allowed else 403):
                    wrong.append((role, "http", response.status_code))
                if not allowed:
                    assert response.json()["outcome"] == "denied_permission"
            else:
                outcome = run_command("close_fiscal_year", payload, world.actors[role])
                expected: tuple[str, str | None] = (
                    ("executed", None)
                    if allowed
                    else ("denied_permission", "forbidden")
                )
                if (outcome.outcome, outcome.error_code) != expected:
                    wrong.append((role, outcome.outcome, outcome.error_code))
            closed = FiscalYearClose.objects.filter(association_id=books.association_id)
            if allowed:
                assert set(closed.values_list("closed_by_type", "closed_by_id")) == {
                    ("staff", world.staff_ids[role])
                }
            else:
                assert not closed.exists()
                assert _state(books.association_id) == before
    assert wrong == []


@pytest.mark.django_db
def test_agent_cannot_close_year(world: World) -> None:
    """protects=an agent can propose closing a year and never close one;
    fails_when=an agent's call is carried out at any level;
    no_claim=one agent; the stored `auto` row is written by raw SQL.
    """
    command = registered_commands()["close_fiscal_year"]
    assert command.agent_may_execute is False and command.moves_money is False
    admin, agent = world.admin, world.agent
    books = _closable(world)
    association_id = books.association_id
    payload = close_year_payload(association_id)

    # At the default level the agent's call is proposed, and nothing is
    # posted or stored but the proposal.
    assert autonomy_level(association_id, "close_fiscal_year") == "suggest"
    before = _state(association_id)
    proposed = run_command("close_fiscal_year", payload, agent)
    assert proposed.outcome == "proposed", proposed
    after = _state(association_id)
    assert after[:4] == before[:4]
    assert after[4] == {
        **before[4],
        "proposal": before[4]["proposal"] + 1,
        "command_result": before[4]["command_result"] + 1,
    }
    assert proposed.result is not None
    proposal = Proposal.objects.get(pk=proposed.result["proposal_id"])
    assert (proposal.command_name, proposal.reason, proposal.status) == (
        "close_fiscal_year",
        "suggest",
        "pending",
    )

    # `auto` is refused for the command, for the association and for the
    # whole company; `suggest` and `off` are accepted.
    for scope in ({"association_id": str(association_id)}, {}):
        refused = run_command(
            "set_autonomy_level",
            {**scope, "command_name": "close_fiscal_year", "level": "auto"},
            admin,
        )
        assert (refused.outcome, refused.error_code, refused.detail) == (
            "rejected_invalid",
            "validation_error",
            "payload: level_not_allowed",
        )
    for level in ("suggest", "off"):
        executed(
            "set_autonomy_level",
            {"command_name": "close_fiscal_year", "level": level},
            admin,
        )
        assert autonomy_level(association_id, "close_fiscal_year") == level

    # A row written around the command, for the association and for the
    # whole company: at `auto` and at `suggest` the agent's call is still
    # only proposed, and at `off` it is blocked. The year is never closed.
    endings = {"auto": "proposed", "suggest": "proposed", "off": "blocked_off"}
    for scope_id in (association_id, None):
        for level, ending in endings.items():
            run_sql(
                "DELETE FROM autonomy_setting WHERE command_name = 'close_fiscal_year'"
            )
            run_sql(
                "INSERT INTO autonomy_setting (company_id, association_id, "
                "command_name, level) VALUES (%s, %s, 'close_fiscal_year', %s)",
                [world.company.id, scope_id, level],
            )
            assert autonomy_level(association_id, "close_fiscal_year") == level
            stored = _state(association_id)
            outcome = run_command("close_fiscal_year", payload, agent)
            assert outcome.outcome == ending, (level, outcome)
            assert _state(association_id)[:4] == stored[:4], level
    assert not FiscalYearClose.objects.filter(association_id=association_id).exists()
    assert year_end_entries(association_id) == []

    # A manager may not approve what a manager may not do. When an
    # accountant approves the proposal, the year is closed with that
    # accountant as the one who closed it.
    denied = run_command(
        "approve_proposal", {"proposal_id": str(proposal.id)}, world.actors["manager"]
    )
    assert denied.outcome == "denied_permission", denied
    assert not FiscalYearClose.objects.filter(association_id=association_id).exists()
    approved = executed(
        "approve_proposal",
        {"proposal_id": str(proposal.id)},
        world.actors["accountant"],
    )
    row = FiscalYearClose.objects.get(association_id=association_id)
    assert str(row.id) == approved["result"]["fiscal_year_close_id"]
    assert (row.closed_by_type, row.closed_by_id, row.first_month) == (
        "staff",
        world.staff_ids["accountant"],
        datetime.date(2025, 1, 1),
    )
    (entry,) = year_end_entries(association_id)
    assert (entry.actor_type, entry.actor_id) == (
        "staff",
        world.staff_ids["accountant"],
    )
    assert str(entry.id) == approved["result"]["closing_entry_id"]


# --- L9-9: the first month of a year waits for the year before ---------------------


@pytest.mark.django_db
def test_first_month_waits_for_prior_year(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=the first month of a year stays open until the year before
    is closed;
    fails_when=January closes with the earlier year open;
    no_claim=one association.
    """
    admin = world.admin
    year = ready_to_close(world)
    association_id = year.association_id
    january = close_payload(association_id, "2026-01")
    before = _state(association_id)

    # Every other condition for closing January 2026 is met: the months
    # before it are closed, the books tie, and there is no bank account.
    # It is refused for the one reason that 2025 is not closed.
    _refused(world, clients, "close_period", january, "prior_year_open")
    assert _state(association_id) == before
    # Another association of the same company closing its 2025 changes
    # nothing for this one.
    other = _closable(world)
    close_year(admin, other.association_id)
    close(admin, other.association_id, "2026-01")
    stored = _state(association_id)
    _refused(world, clients, "close_period", january, "prior_year_open")
    assert _state(association_id) == stored
    assert books_of(association_id).periods["2026-01"].status == "open"
    # February is not the first month of a year, and is held up only by
    # January being open.
    _refused(
        world,
        clients,
        "close_period",
        close_payload(association_id, "2026-02"),
        "earlier_period_open",
    )

    # Once the association's own 2025 is closed, January closes, and its
    # stored balances hold the closing entry: the fund balance accounts
    # took the year's result in the month.
    result = close_year(admin, association_id)
    closed = close(admin, association_id, "2026-01")
    assert closed["accounts"] == 26
    balances = stored_balances(books_of(association_id).periods["2026-01"].id)
    assert balances["operating_fund_balance"] == (-100_000, 0, 41_900, -141_900)
    assert balances["reserve_fund_balance"] == (-200_000, 0, 9_800, -209_800)
    # Revenue opened the month with all of 2025 in it and closes at zero.
    assert balances["operating_assessment_revenue"] == (-48_000, 48_000, 0, 0)
    assert balances["expense_roofing"] == (2_500, 0, 2_500, 0)
    close(admin, association_id, "2026-02")

    # The first month of a ledger has no period before it, and is not
    # refused for this reason: in a ledger that starts in January, and in
    # one that starts in the first month of a fiscal year that begins in
    # July.
    fresh = new_books(admin)
    assert not FiscalYearClose.objects.filter(
        association_id=fresh.association_id
    ).exists()
    close(admin, fresh.association_id, "2025-01")
    july = books_from(admin, 7, "2025-07")
    close(admin, july.association_id, "2025-07")
    assert not FiscalYearClose.objects.filter(
        association_id=july.association_id
    ).exists()

    # A `year_end` entry cannot be reversed.
    for entry_date in ("2026-03-01", "2026-12-31"):
        _refused(
            world,
            clients,
            "reverse_journal_entry",
            {
                "entry_id": result["closing_entry_id"],
                "entry_date": entry_date,
                "memo": "Not to be undone",
            },
            "not_reversible",
        )
    assert len(year_end_entries(association_id)) == 1
    assert not JournalEntry.objects.filter(
        reverses_entry_id=result["closing_entry_id"]
    ).exists()


# --- L9-10: a fiscal year that does not start in January ---------------------------


@pytest.mark.django_db
def test_fiscal_year_from_july(world: World, clients: dict[str, ApiClient]) -> None:
    """protects=a year that starts in July closes at the end of June, also
    when the books start mid-year;
    fails_when=the calendar year is used, or the part year is skipped;
    no_claim=one association.
    """
    admin = world.admin
    books = books_from(admin, 7, "2025-06", operating=10_000, reserve=20_000)
    association_id = books.association_id
    assert [label for label, _, _ in periods_of(association_id)] == months(
        "2025-06", 12
    )

    def refused(payload: dict[str, Any], code: str, command: str) -> None:
        _refused(world, clients, command, payload, code)

    # June 2025, the one month of the fiscal year 2024-07 in the books:
    # 5,000 earned and 700 spent in the operating fund, and 200 of interest
    # in the reserve fund.
    general_entry(
        admin,
        books,
        "2025-06-10",
        "operating_cash",
        "operating_assessment_revenue",
        5_000,
    )
    general_entry(admin, books, "2025-06-20", "expense_pool", "operating_cash", 700)
    general_entry(
        admin, books, "2025-06-30", "reserve_cash", "reserve_interest_income", 200
    )
    # The calendar year is no fiscal year of this association.
    refused(
        close_year_payload(association_id, "2025-01"),
        "not_fiscal_year_start",
        "close_fiscal_year",
    )
    # June is open: its year cannot be closed yet.
    refused(
        close_year_payload(association_id, "2024-07"), "year_open", "close_fiscal_year"
    )
    close(admin, association_id, "2025-06")
    # Before the year is closed, July's balance sheet shows June's result
    # as the result of earlier years.
    sheet = statement("balance sheet", association_id, "2025-07")
    assert fund_of(sheet, "operating")["fund_balance"]["prior_years_net_cents"] == 4_300
    assert fund_of(sheet, "reserve")["fund_balance"]["prior_years_net_cents"] == 200
    # July, the first month of the next fiscal year, waits for it.
    refused(close_payload(association_id, "2025-07"), "prior_year_open", "close_period")

    # Once June is closed, the fiscal year 2024-07 closes with an entry
    # dated 2025-07-01 that carries June's result.
    first = close_year(admin, association_id, "2024-07")
    assert first["funds"] == [
        {"code": "operating", "net_cents": 4_300},
        {"code": "reserve", "net_cents": 200},
    ]
    entry = JournalEntry.objects.get(pk=first["closing_entry_id"])
    assert (entry.entry_date, entry.kind, entry.memo) == (
        datetime.date(2025, 7, 1),
        "year_end",
        "Close of fiscal year 2024-07",
    )
    assert entry_lines(entry.id) == [
        ("3000", "operating_fund_balance", -4_300),
        ("3500", "reserve_fund_balance", -200),
        ("4000", "operating_assessment_revenue", 5_000),
        ("4600", "reserve_interest_income", 200),
        ("6110", "expense_pool", -700),
    ]
    row = stored_year(first["fiscal_year_close_id"])
    assert (row.first_month, row.last_day) == (
        datetime.date(2024, 7, 1),
        datetime.date(2025, 6, 30),
    )
    sheet = statement("balance sheet", association_id, "2025-07")
    for fund, cents in (("operating", 14_300), ("reserve", 20_200)):
        fund_balance = fund_of(sheet, fund)["fund_balance"]
        assert fund_balance["prior_years_net_cents"] == 0
        assert fund_balance["end_cents"] == cents

    # The next year, 2025-07, ends in June 2026, and the books stop in May.
    refused(
        close_year_payload(association_id, "2025-07"), "no_period", "close_fiscal_year"
    )
    # With the months from June 2026 opened it is still open.
    open_year(admin, association_id, "2026-06")
    assert [label for label, _, _ in periods_of(association_id)] == months(
        "2025-06", 24
    )
    refused(
        close_year_payload(association_id, "2025-07"), "year_open", "close_fiscal_year"
    )
    # The twelve months to June 2026: 8,000 earned and 1,000 spent in the
    # operating fund, and 500 spent in the reserve fund, a loss.
    books = books_of(association_id)
    general_entry(
        admin,
        books,
        "2025-10-05",
        "operating_cash",
        "operating_assessment_revenue",
        8_000,
    )
    general_entry(admin, books, "2026-02-14", "expense_pool", "operating_cash", 1_000)
    general_entry(admin, books, "2026-06-30", "expense_painting", "reserve_cash", 500)
    # July 2026 belongs to the year after: no part of what is closed.
    general_entry(admin, books, "2026-07-01", "expense_pool", "operating_cash", 40)
    close_months(admin, association_id, "2025-07", 11)
    refused(
        close_year_payload(association_id, "2025-07"), "year_open", "close_fiscal_year"
    )
    close(admin, association_id, "2026-06")
    # July 2026, the first month of the third year in the books, waits for
    # the second year, though the first is closed.
    refused(close_payload(association_id, "2026-07"), "prior_year_open", "close_period")

    # With the twelve months to June 2026 closed, the year closes with an
    # entry dated 2026-07-01 that carries only those twelve months' result.
    second = close_year(admin, association_id, "2025-07")
    assert second["funds"] == [
        {"code": "operating", "net_cents": 7_000},
        {"code": "reserve", "net_cents": -500},
    ]
    entry = JournalEntry.objects.get(pk=second["closing_entry_id"])
    assert (entry.entry_date, entry.kind, entry.memo) == (
        datetime.date(2026, 7, 1),
        "year_end",
        "Close of fiscal year 2025-07",
    )
    assert entry_lines(entry.id) == [
        ("3000", "operating_fund_balance", -7_000),
        ("3500", "reserve_fund_balance", 500),
        ("4000", "operating_assessment_revenue", 8_000),
        ("6110", "expense_pool", -1_000),
        ("7200", "expense_painting", -500),
    ]
    assert [
        (row.first_month, row.last_day)
        for row in FiscalYearClose.objects.filter(
            association_id=association_id
        ).order_by("first_month")
    ] == [
        (datetime.date(2024, 7, 1), datetime.date(2025, 6, 30)),
        (datetime.date(2025, 7, 1), datetime.date(2026, 6, 30)),
    ]

    # The balance sheet of July 2026: nothing is left as a result of
    # earlier years, and each fund balance account holds its opening amount
    # plus both years' results.
    sheet = statement("balance sheet", association_id, "2026-07")
    assert sheet["fiscal_year"] == {"first_month": "2026-07", "last_month": "2027-06"}
    accounts = position_rows(sheet)
    assert accounts["3000"] == 10_000 + 4_300 + 7_000
    assert accounts["3500"] == 20_000 + 200 - 500
    for fund in sheet["funds"]:
        assert fund["fund_balance"]["prior_years_net_cents"] == 0
    # The year so far is July's own 40 of pool.
    assert fund_of(sheet, "operating")["fund_balance"]["net_income_ytd_cents"] == -40
    assert fund_of(sheet, "reserve")["fund_balance"]["net_income_ytd_cents"] == 0
    assert_statements_tie(association_id, every_month=True)
    # July 2026 closes now that the year before it is closed.
    close(admin, association_id, "2026-07")
