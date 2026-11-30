"""The ledger rules the database enforces (L2-1 to L2-8), checked with rows
written by raw SQL as the app role, around the commands.

A deferred constraint trigger never fires in a test whose transaction is
rolled back, so these tests run the deferred constraints themselves with
SET CONSTRAINTS ALL IMMEDIATE. The same refusals at a real COMMIT are in
test_real_commit.py.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import (
    DatabaseError,
    IntegrityError,
    ProgrammingError,
    connection,
    transaction,
)

from actions.tests.world import World
from conftest import TwoCompanies
from ledger.models import Account, Fund, JournalEntry, JournalLine, Period
from ledger.tests.books import (
    Books,
    books_of,
    check_constraints_now,
    close_period,
    insert_balanced_pair,
    insert_entry,
    insert_line,
    new_books,
    refused_when_checked,
    run_sql,
)
from tenancy.context import set_company

LEDGER_TABLES = (
    "ledger_fund",
    "ledger_account",
    "ledger_period",
    "journal_entry",
    "journal_line",
)

# Rows the owner-role tests make for themselves: the owner alias cannot see
# what the default connection has not committed.
OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000d1")


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def _column(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "column_name", None)
    return None if name is None else str(name)


def _refused_by(constraint: str, books: Books, entry_id: UUID, **line: Any) -> None:
    """A line is refused at its INSERT by the named constraint."""
    arguments: dict[str, Any] = {
        "line_number": 1,
        "role": "expense_plumbing",
        "amount_cents": 100,
        **line,
    }
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert_line(books, entry_id, **arguments)
    assert _constraint(error.value) == constraint, line


def _current_user(using: str = "default") -> str:
    ((user,),) = run_sql("SELECT current_user", using=using)
    return str(user)


# --- L2-1, L2-2: an entry balances inside every fund -------------------------


@pytest.mark.django_db
def test_entry_off_by_one_cent_is_refused_when_checked(books: Books) -> None:
    """An entry whose lines are off by one cent in total is refused when the
    deferred constraints run, and the same entry to the cent is accepted."""
    assert _current_user() == "homeagent_app"
    before = JournalEntry.objects.count()
    with refused_when_checked("does not balance in fund .* off by 1 cents"):
        entry_id = insert_entry(books, "2025-03-10", 2)
        insert_line(books, entry_id, 1, "expense_plumbing", 1_000)
        insert_line(books, entry_id, 2, "operating_cash", -999)
    with refused_when_checked("does not balance in fund .* off by -1 cents"):
        entry_id = insert_entry(books, "2025-03-10", 2)
        insert_line(books, entry_id, 1, "expense_plumbing", 1_000)
        insert_line(books, entry_id, 2, "operating_cash", -1_001)
    assert JournalEntry.objects.count() == before

    entry_id = insert_entry(books, "2025-03-10", 2)
    insert_line(books, entry_id, 1, "expense_plumbing", 1_000)
    insert_line(books, entry_id, 2, "operating_cash", -1_000)
    check_constraints_now()
    assert JournalEntry.objects.count() == before + 1


@pytest.mark.django_db
def test_entry_balanced_only_across_funds_is_refused_when_checked(
    books: Books,
) -> None:
    """An entry that sums to zero in total but not inside each fund is
    refused; with each fund's lines summing to zero it is accepted."""
    with refused_when_checked("does not balance in fund"):
        entry_id = insert_entry(books, "2025-03-10", 2)
        insert_line(books, entry_id, 1, "operating_cash", 500)
        insert_line(books, entry_id, 2, "reserve_fund_balance", -500)
    with refused_when_checked("does not balance in fund"):
        entry_id = insert_entry(books, "2025-03-10", 4)
        insert_line(books, entry_id, 1, "operating_cash", 500)
        insert_line(books, entry_id, 2, "operating_fund_balance", -499)
        insert_line(books, entry_id, 3, "reserve_cash", 300)
        insert_line(books, entry_id, 4, "reserve_fund_balance", -301)

    entry_id = insert_entry(books, "2025-03-10", 4)
    insert_line(books, entry_id, 1, "operating_cash", 500)
    insert_line(books, entry_id, 2, "operating_fund_balance", -500)
    insert_line(books, entry_id, 3, "reserve_cash", 300)
    insert_line(books, entry_id, 4, "reserve_fund_balance", -300)
    check_constraints_now()


# --- L2-3: an entry has exactly the lines it was posted with -----------------


@pytest.mark.django_db
def test_entry_must_have_the_lines_it_declares(books: Books) -> None:
    """An entry with no line, with one line, with fewer lines than its
    line_count and with more are all refused when checked, and an entry
    cannot declare fewer than two lines at all."""
    with refused_when_checked("has 0 lines, not the 2 it was posted with"):
        insert_entry(books, "2025-03-10", 2)
    with refused_when_checked("has 1 lines, not the 2 it was posted with"):
        entry_id = insert_entry(books, "2025-03-10", 2)
        insert_line(books, entry_id, 1, "expense_plumbing", 1_000)
    # Balanced, and still not the entry that was declared.
    with refused_when_checked("has 2 lines, not the 3 it was posted with"):
        entry_id = insert_entry(books, "2025-03-10", 3)
        insert_balanced_pair(books, entry_id)
    with refused_when_checked("has 4 lines, not the 2 it was posted with"):
        entry_id = insert_entry(books, "2025-03-10", 2)
        insert_balanced_pair(books, entry_id, 1)
        insert_balanced_pair(books, entry_id, 3)

    for line_count in (0, 1):
        with pytest.raises(IntegrityError) as error, transaction.atomic():
            insert_entry(books, "2025-03-10", line_count)
        assert _constraint(error.value) == "journal_entry_line_count_check"


@pytest.mark.django_db
def test_lines_added_to_an_entry_already_checked_are_refused(books: Books) -> None:
    """A balanced pair added to an entry after it passed its check is
    refused at the next check: the count no longer matches."""
    entry_id = insert_entry(books, "2025-03-10", 2)
    insert_balanced_pair(books, entry_id)
    check_constraints_now()
    with refused_when_checked("has 4 lines, not the number it was posted with"):
        insert_balanced_pair(books, entry_id, 3)
    # One line more is refused the same way, before its imbalance is.
    with refused_when_checked("has 3 lines, not the number it was posted with"):
        insert_line(books, entry_id, 3, "expense_plumbing", 1)
    assert JournalLine.objects.filter(entry_id=entry_id).count() == 2


# --- L2-4: posted entries are never edited or deleted ------------------------


def _owner_books() -> tuple[UUID, UUID]:
    """A company with one balanced entry of two lines, written through the
    owner alias. Returns (entry id, period id)."""
    set_company(OWNER_COMPANY, using="owner")

    def one(sql: str, params: list[Any]) -> UUID:
        ((value,),) = run_sql(sql, params, using="owner")
        assert isinstance(value, UUID)
        return value

    run_sql(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Ledger Management')",
        [OWNER_COMPANY],
        using="owner",
    )
    association_id = one(
        "INSERT INTO association (company_id, name, kind, state) "
        "VALUES (%s, 'Owner Ledger Association', 'hoa', 'TX') RETURNING id",
        [OWNER_COMPANY],
    )
    scope = [OWNER_COMPANY, association_id]
    fund_id = one(
        "INSERT INTO ledger_fund (company_id, association_id, code, name) "
        "VALUES (%s, %s, 'operating', 'Operating fund') RETURNING id",
        scope,
    )
    account_ids = [
        one(
            "INSERT INTO ledger_account (company_id, association_id, fund_id, code, "
            "role, name, type, subledger) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, 'none') RETURNING id",
            [*scope, fund_id, code, role, role, kind],
        )
        for code, role, kind in (
            ("1000", "operating_cash", "asset"),
            ("6200", "expense_plumbing", "expense"),
        )
    ]
    period_id = one(
        "INSERT INTO ledger_period (company_id, association_id, first_day, last_day) "
        "VALUES (%s, %s, '2025-03-01', '2025-03-31') RETURNING id",
        scope,
    )
    entry_id = one(
        "INSERT INTO journal_entry (company_id, association_id, period_id, "
        "entry_date, kind, memo, line_count, actor_type, command_name, request_id) "
        "VALUES (%s, %s, %s, '2025-03-10', 'general', 'Owner entry', 2, 'system', "
        "'raw_sql', %s) RETURNING id",
        [*scope, period_id, uuid4()],
    )
    for number, (account_id, cents) in enumerate(
        zip(account_ids, (-750, 750), strict=True), start=1
    ):
        run_sql(
            "INSERT INTO journal_line (company_id, association_id, entry_id, "
            "line_number, account_id, fund_id, subledger, amount_cents) "
            "VALUES (%s, %s, %s, %s, %s, %s, 'none', %s)",
            [*scope, entry_id, number, account_id, fund_id, cents],
            using="owner",
        )
    # The rows are a valid entry: the deferred constraints accept them.
    check_constraints_now(using="owner")
    return entry_id, period_id


@pytest.mark.django_db(databases=["default", "owner"])
def test_posted_entries_are_immutable(books: Books) -> None:
    """protects=posted entries and lines cannot be edited or deleted by any
    role;
    fails_when=an `UPDATE`, `DELETE` or `TRUNCATE` succeeds for the app role
    or the owner role;
    no_claim=the owner role can still drop the triggers.
    """
    # As the app role, on the entries the fixture posted through commands.
    assert _current_user() == "homeagent_app"
    entry = JournalEntry.objects.filter(kind="general").get()
    line = JournalLine.objects.filter(entry=entry, line_number=1).get()
    stored = (
        list(JournalEntry.objects.order_by("id").values_list()),
        list(JournalLine.objects.order_by("id").values_list()),
    )
    attempts: list[tuple[str, list[Any]]] = [
        ("UPDATE journal_entry SET memo = 'Rewritten' WHERE id = %s", [entry.id]),
        ("UPDATE journal_entry SET line_count = 3 WHERE id = %s", [entry.id]),
        ("DELETE FROM journal_entry WHERE id = %s", [entry.id]),
        ("TRUNCATE journal_entry", []),
        ("TRUNCATE journal_entry CASCADE", []),
        ("UPDATE journal_line SET amount_cents = 1 WHERE id = %s", [line.id]),
        ("DELETE FROM journal_line WHERE id = %s", [line.id]),
        ("DELETE FROM journal_line WHERE entry_id = %s", [entry.id]),
        ("TRUNCATE journal_line", []),
        ("TRUNCATE journal_entry, journal_line", []),
    ]
    for sql, params in attempts:
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            run_sql(sql, params)
    # The ORM is refused the same way.
    with pytest.raises(ProgrammingError), transaction.atomic():
        JournalEntry.objects.filter(pk=entry.id).update(memo="Rewritten")
    with pytest.raises(ProgrammingError), transaction.atomic():
        JournalLine.objects.filter(pk=line.id).delete()
    assert stored == (
        list(JournalEntry.objects.order_by("id").values_list()),
        list(JournalLine.objects.order_by("id").values_list()),
    )

    # As the owner role, which holds every privilege: the triggers refuse.
    entry_id, _ = _owner_books()
    assert _current_user("owner") == "homeagent_owner"
    owner_attempts = [
        ("UPDATE journal_entry SET memo = 'Rewritten' WHERE id = %s", "journal_entry"),
        ("DELETE FROM journal_entry WHERE id = %s", "journal_entry"),
        (
            "UPDATE journal_line SET amount_cents = 1 WHERE entry_id = %s",
            "journal_line",
        ),
        ("DELETE FROM journal_line WHERE entry_id = %s", "journal_line"),
    ]
    for sql, table in owner_attempts:
        with (
            pytest.raises(ProgrammingError, match=f"{table} is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, [entry_id], using="owner")
    assert run_sql(
        "SELECT memo, line_count FROM journal_entry WHERE id = %s",
        [entry_id],
        using="owner",
    ) == [("Owner entry", 2)]
    assert run_sql(
        "SELECT amount_cents FROM journal_line WHERE entry_id = %s "
        "ORDER BY line_number",
        [entry_id],
        using="owner",
    ) == [(-750,), (750,)]
    # The statements above did find rows: with nothing to touch they pass,
    # because a row-level trigger fires once per row.
    assert (
        run_sql("DELETE FROM journal_line WHERE entry_id = %s", [uuid4()], "owner")
        == []
    )


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_truncate_the_journal() -> None:
    """protects=posted entries and lines cannot be edited or deleted by any
    role;
    fails_when=an `UPDATE`, `DELETE` or `TRUNCATE` succeeds for the app role
    or the owner role;
    no_claim=the owner role can still drop the triggers.
    """
    # No fixture and no insert in this test: a TRUNCATE waits for any other
    # transaction that has touched the table, and in the same transaction as
    # an insert it fails earlier, on pending trigger events, which would
    # prove nothing about the triggers.
    assert _current_user("owner") == "homeagent_owner"
    for sql in (
        # The lines together with the matches of child 7, which reference
        # them.
        "TRUNCATE journal_line, bank_match",
        # The journal together with the four document tables of child 3,
        # which reference journal_entry, the two tables of child 6, which
        # reference journal_entry and vendor_bill, the matches of child
        # 7, which reference journal_line, and the closed years of child 9,
        # which reference journal_entry; and with the inbox's handling,
        # `email_handling`, which references vendor_bill
        # (docs/specs/i2-a-next-step-in-the-inbox.md); and with the due
        # days a person gave a bill, `vendor_bill_due_day`, which reference
        # vendor_bill too (docs/specs/w1-when-it-is-due.md).
        (
            "TRUNCATE journal_entry, journal_line, owner_charge, owner_payment, "
            "owner_application, vendor_bill, vendor_bill_approval, vendor_payment, "
            "bank_match, ledger_fiscal_year_close, email_handling, "
            "vendor_bill_due_day"
        ),
        "TRUNCATE journal_entry CASCADE",
        "TRUNCATE ledger_period CASCADE",
        "TRUNCATE ledger_account CASCADE",
        "TRUNCATE ledger_fund CASCADE",
    ):
        with (
            pytest.raises(ProgrammingError, match="is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")
    # On its own, journal_entry is refused before its trigger is asked:
    # journal_line references it. With its lines and nothing else it is
    # refused the same way: the document tables reference it too. And with
    # the four document tables as well, since child 6: the payment of a bill
    # references it, and the approval and the payment reference the bill.
    # Since child 7 journal_line on its own is refused the same way, and so
    # is the journal with the six tables of children 3 and 6: a match
    # references a journal line. Since child 9 the journal with those six
    # and the matches is refused the same way: a closed year references its
    # closing entry.
    for sql in (
        "TRUNCATE journal_entry",
        "TRUNCATE journal_entry, journal_line",
        (
            "TRUNCATE journal_entry, journal_line, owner_charge, owner_payment, "
            "owner_application, vendor_bill"
        ),
        "TRUNCATE journal_line",
        (
            "TRUNCATE journal_entry, journal_line, owner_charge, owner_payment, "
            "owner_application, vendor_bill, vendor_bill_approval, vendor_payment"
        ),
        (
            "TRUNCATE journal_entry, journal_line, owner_charge, owner_payment, "
            "owner_application, vendor_bill, vendor_bill_approval, vendor_payment, "
            "bank_match"
        ),
    ):
        with pytest.raises(DatabaseError), transaction.atomic(using="owner"):
            run_sql(sql, using="owner")


@pytest.mark.django_db
def test_funds_and_accounts_do_not_change_under_posted_lines(books: Books) -> None:
    """The app role cannot rename, move, delete or truncate a fund or an
    account once it exists."""
    account = books.accounts["operating_cash"]
    attempts: list[tuple[str, list[Any]]] = [
        ("UPDATE ledger_account SET name = 'Renamed' WHERE id = %s", [account.id]),
        (
            "UPDATE ledger_account SET subledger = 'owner' WHERE id = %s",
            [account.id],
        ),
        ("DELETE FROM ledger_account WHERE id = %s", [account.id]),
        ("TRUNCATE ledger_account CASCADE", []),
        ("UPDATE ledger_fund SET code = 'reserve' WHERE id = %s", [account.fund_id]),
        ("DELETE FROM ledger_fund WHERE id = %s", [account.fund_id]),
        ("TRUNCATE ledger_fund CASCADE", []),
    ]
    for sql, params in attempts:
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            run_sql(sql, params)
    assert Account.objects.get(pk=account.id).name == "Operating cash"
    # The company's funds: two on each of the fixture's two ledgers.
    assert Fund.objects.count() == 4


@pytest.mark.django_db
def test_ledger_triggers_and_privileges_exist() -> None:
    """The eight triggers are in place and enabled, the two that check an
    entry are deferred to COMMIT, and the app role holds SELECT and INSERT on
    the five tables and UPDATE on ledger_period alone."""
    triggers = run_sql(
        "SELECT tgrelid::regclass::text, tgname, tgenabled, tgdeferrable, "
        "tginitdeferred FROM pg_trigger "
        "WHERE tgrelid::regclass::text = ANY(%s) AND NOT tgisinternal "
        "ORDER BY 1, 2",
        [list(LEDGER_TABLES)],
    )
    assert triggers == [
        ("journal_entry", "journal_entry_has_lines", "O", True, True),
        ("journal_entry", "journal_entry_immutable", "O", False, False),
        ("journal_entry", "journal_entry_no_truncate", "O", False, False),
        ("journal_entry", "journal_entry_period_open", "O", False, False),
        ("journal_line", "journal_line_balanced", "O", True, True),
        ("journal_line", "journal_line_immutable", "O", False, False),
        ("journal_line", "journal_line_no_truncate", "O", False, False),
        ("ledger_period", "ledger_period_only_closes", "O", False, False),
    ]
    grants: dict[str, list[str]] = {table: [] for table in LEDGER_TABLES}
    for table, privilege in run_sql(
        "SELECT table_name, privilege_type FROM information_schema.role_table_grants "
        "WHERE table_name = ANY(%s) AND grantee = 'homeagent_app' ORDER BY 1, 2",
        [list(LEDGER_TABLES)],
    ):
        grants[table].append(privilege)
    assert grants == {
        "ledger_fund": ["INSERT", "SELECT"],
        "ledger_account": ["INSERT", "SELECT"],
        "ledger_period": ["INSERT", "SELECT", "UPDATE"],
        "journal_entry": ["INSERT", "SELECT"],
        "journal_line": ["INSERT", "SELECT"],
    }


# --- L2-5: nothing posts into a closed period --------------------------------


@pytest.mark.django_db
def test_closed_period_refuses_entries(books: Books) -> None:
    """protects=nothing posts into a closed month;
    fails_when=an insert dated in a closed period succeeds;
    no_claim=does not cover the close command, which is child 4.
    """
    # Open, March takes an entry.
    entry_id = insert_entry(books, "2025-03-10", 2)
    insert_balanced_pair(books, entry_id)
    check_constraints_now()

    close_period(books.periods["2025-03"].id)
    before = JournalEntry.objects.count()
    for entry_date in ("2025-03-01", "2025-03-10", "2025-03-31"):
        with (
            pytest.raises(ProgrammingError, match="period is closed"),
            transaction.atomic(),
        ):
            insert_entry(books, entry_date, 2)
    assert JournalEntry.objects.count() == before
    # The months on either side are still open.
    for entry_date in ("2025-02-28", "2025-04-01"):
        entry_id = insert_entry(books, entry_date, 2)
        insert_balanced_pair(books, entry_id)
    check_constraints_now()
    assert JournalEntry.objects.count() == before + 2


@pytest.mark.django_db
def test_entry_date_must_be_inside_its_period(books: Books) -> None:
    """An entry dated the day before its period begins, the day after it
    ends, or in another year is refused."""
    march = books.periods["2025-03"].id
    for entry_date in ("2025-02-28", "2025-04-01", "2024-03-10", "2026-03-10"):
        with (
            pytest.raises(ProgrammingError, match="is outside its period"),
            transaction.atomic(),
        ):
            insert_entry(books, entry_date, 2, period_id=march)
    for entry_date in ("2025-03-01", "2025-03-31"):
        entry_id = insert_entry(books, entry_date, 2)
        insert_balanced_pair(books, entry_id)
    check_constraints_now()


@pytest.mark.django_db
def test_entry_cannot_name_a_period_it_does_not_belong_to(
    world: World, books: Books, two_companies: TwoCompanies
) -> None:
    """An entry naming another company's period, a period of another
    association of its own company, or no period that exists is refused."""
    b = two_companies.b
    set_company(b.id)
    other_company_period = books_of(b.association_ids[0]).periods["2025-03"].id
    set_company(world.company.id)
    other_books = new_books(world.admin)

    # Another company's period is not visible through the fence.
    with (
        pytest.raises(ProgrammingError, match="is not visible"),
        transaction.atomic(),
    ):
        insert_entry(books, "2025-03-10", 2, period_id=other_company_period)
    with (
        pytest.raises(ProgrammingError, match="is not visible"),
        transaction.atomic(),
    ):
        insert_entry(books, "2025-03-10", 2, period_id=uuid4())
    # A period of the same company and another association is visible, and
    # the composite reference refuses it.
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert_entry(
            books, "2025-03-10", 2, period_id=other_books.periods["2025-03"].id
        )
    assert _constraint(error.value) == "journal_entry_period_id_same_association"


# --- L2-6: a period only closes ----------------------------------------------


@pytest.mark.django_db(databases=["default", "owner"])
def test_period_only_closes(world: World, books: Books) -> None:
    """A period refuses reopening, a change to its dates or its identity, a
    change that is not a close, and deletion, for the app role and for the
    owner role; closing it is the one change it takes."""
    march = books.periods["2025-03"]
    april = books.periods["2025-04"]

    def refused(sql: str, params: list[Any], message: str) -> None:
        with pytest.raises(ProgrammingError, match=message), transaction.atomic():
            run_sql(sql, params)

    only_closed = "a period can only be closed"
    # While open: its dates, its association and a change that closes nothing.
    for sql in (
        "UPDATE ledger_period SET last_day = '2025-03-30' WHERE id = %s",
        (
            "UPDATE ledger_period SET first_day = '2025-02-01', "
            "last_day = '2025-02-28' WHERE id = %s"
        ),
        "UPDATE ledger_period SET closed_at = now() WHERE id = %s",
        "UPDATE ledger_period SET status = 'open' WHERE id = %s",
        # Closing and changing the dates in one statement.
        (
            "UPDATE ledger_period SET status = 'closed', first_day = '2026-03-01', "
            "last_day = '2026-03-31' WHERE id = %s"
        ),
        "UPDATE ledger_period SET status = 'closed', id = uuidv7() WHERE id = %s",
    ):
        refused(sql, [march.id], only_closed)
    # Closing and moving it to another association in one statement.
    refused(
        "UPDATE ledger_period SET status = 'closed', association_id = %s WHERE id = %s",
        [world.company.association_ids[1], march.id],
        only_closed,
    )
    refused("DELETE FROM ledger_period WHERE id = %s", [march.id], "permission denied")
    assert Period.objects.get(pk=march.id).status == "open"

    # Closing takes the closer and the time with it.
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE ledger_period SET status = 'closed', closed_at = now(), "
            "closed_by_type = 'staff', closed_by_id = %s WHERE id = %s",
            [uuid4(), march.id],
        )
        assert cursor.rowcount == 1
    closed = Period.objects.get(pk=march.id)
    assert (closed.status, closed.closed_by_type) == ("closed", "staff")
    assert closed.closed_at is not None

    # Closed: it does not reopen, and nothing else about it changes.
    for sql in (
        "UPDATE ledger_period SET status = 'open' WHERE id = %s",
        (
            "UPDATE ledger_period SET status = 'open', closed_at = NULL, "
            "closed_by_type = NULL, closed_by_id = NULL WHERE id = %s"
        ),
        "UPDATE ledger_period SET status = 'closed' WHERE id = %s",
        "UPDATE ledger_period SET closed_at = now() WHERE id = %s",
        "UPDATE ledger_period SET last_day = '2025-03-30' WHERE id = %s",
    ):
        refused(sql, [march.id], only_closed)
    refused("DELETE FROM ledger_period WHERE id = %s", [march.id], "permission denied")
    refused("TRUNCATE ledger_period CASCADE", [], "permission denied")
    assert Period.objects.get(pk=march.id).status == "closed"

    # An open period cannot carry a closer.
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        run_sql(
            "INSERT INTO ledger_period (company_id, association_id, first_day, "
            "last_day, closed_at) VALUES (%s, %s, '2026-01-01', '2026-01-31', now())",
            [books.company_id, books.association_id],
        )
    assert _constraint(error.value) == "ledger_period_open_has_no_closer_check"
    assert Period.objects.get(pk=april.id).status == "open"

    # The owner role holds DELETE and UPDATE; the trigger refuses it too.
    _, owner_period = _owner_books()
    for sql, message in (
        ("DELETE FROM ledger_period WHERE id = %s", "a period is never deleted"),
        (
            "UPDATE ledger_period SET last_day = '2025-03-30' WHERE id = %s",
            only_closed,
        ),
    ):
        with (
            pytest.raises(ProgrammingError, match=message),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, [owner_period], using="owner")
    close_period(owner_period, using="owner")
    with (
        pytest.raises(ProgrammingError, match=only_closed),
        transaction.atomic(using="owner"),
    ):
        run_sql(
            "UPDATE ledger_period SET status = 'open' WHERE id = %s",
            [owner_period],
            using="owner",
        )
    assert run_sql(
        "SELECT status FROM ledger_period WHERE id = %s", [owner_period], "owner"
    ) == [("closed",)]


@pytest.mark.django_db
def test_a_period_is_one_calendar_month(books: Books) -> None:
    """A period that does not start on the first of a month or end on that
    month's last day is refused, and so is a second period for a month."""
    scope = [books.company_id, books.association_id]
    insert = (
        "INSERT INTO ledger_period (company_id, association_id, first_day, last_day) "
        "VALUES (%s, %s, %s, %s)"
    )
    for first_day, last_day in (
        ("2026-01-02", "2026-01-31"),
        ("2026-01-01", "2026-01-30"),
        ("2026-01-01", "2026-02-28"),
        ("2026-02-01", "2026-02-29"),
        ("2026-01-01", "2025-12-31"),
    ):
        with pytest.raises(DatabaseError), transaction.atomic():
            run_sql(insert, [*scope, first_day, last_day])
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        run_sql(insert, [*scope, "2025-03-01", "2025-03-31"])
    assert _constraint(error.value) == "ledger_period_association_first_day_uniq"
    run_sql(insert, [*scope, "2028-02-01", "2028-02-29"])
    assert Period.objects.filter(association_id=books.association_id).count() == 13


# --- L2-7: what a line may reference -----------------------------------------


@pytest.mark.django_db
def test_line_references_stay_in_one_association(
    world: World, books: Books, two_companies: TwoCompanies
) -> None:
    """protects=a line touches only its own association's accounts and units;
    fails_when=a line naming another association's account or unit, or
    another company's row, is accepted;
    no_claim=vendors are company-wide by design.
    """
    a, b = world.company, two_companies.b
    set_company(b.id)
    b_books = books_of(b.association_ids[0])
    b_entry = JournalEntry.objects.filter(kind="general").get().id
    set_company(a.id)
    other_books = new_books(world.admin)
    other_entry = insert_entry(other_books, "2025-03-10", 2)
    insert_balanced_pair(other_books, other_entry)
    entry_id = insert_entry(books, "2025-03-10", 2)
    owner = {"role": "assessments_receivable"}

    # Another association of the same company: its account, alone and with
    # its own fund; its unit; its entry.
    other_cash = other_books.accounts["operating_cash"]
    _refused_by(
        "journal_line_account_fund_subledger_match",
        books,
        entry_id,
        account_id=other_cash.id,
    )
    _refused_by(
        "journal_line_account_fund_subledger_match",
        books,
        entry_id,
        account_id=other_cash.id,
        fund_id=other_cash.fund_id,
    )
    _refused_by(
        "journal_line_unit_id_same_association",
        books,
        entry_id,
        **owner,
        unit_id=a.unit_ids[1],
    )
    _refused_by(
        "journal_line_entry_id_same_association", books, other_entry, line_number=3
    )

    # Another company: its account, its unit, its vendor, its entry.
    b_cash = b_books.accounts["operating_cash"]
    _refused_by(
        "journal_line_account_id_same_company", books, entry_id, account_id=b_cash.id
    )
    _refused_by(
        "journal_line_fund_id_same_company",
        books,
        entry_id,
        fund_id=b_cash.fund_id,
    )
    _refused_by(
        "journal_line_unit_id_same_company",
        books,
        entry_id,
        **owner,
        unit_id=b.unit_ids[0],
    )
    _refused_by(
        "journal_line_vendor_id_same_company",
        books,
        entry_id,
        role="operating_payable",
        vendor_id=b.vendor_id,
    )
    _refused_by("journal_line_entry_id_same_company", books, b_entry, line_number=3)

    # The same lines with the association's own rows are accepted, so each
    # refusal above is the reference and nothing else.
    insert_line(
        books, entry_id, 1, "assessments_receivable", 100, unit_id=a.unit_ids[0]
    )
    insert_line(books, entry_id, 2, "operating_payable", -100, vendor_id=a.vendor_id)
    check_constraints_now()


@pytest.mark.django_db
def test_line_carries_its_accounts_fund_and_subledger(
    world: World, books: Books
) -> None:
    """A line whose fund_id is not its account's, or whose subledger is not
    its account's, is refused."""
    unit_id, vendor_id = world.company.unit_ids[0], world.company.vendor_id
    entry_id = insert_entry(books, "2025-03-10", 2)
    reserve_fund = books.accounts["reserve_cash"].fund_id
    match = "journal_line_account_fund_subledger_match"
    # An operating account filed under the reserve fund would let an entry
    # balance in the wrong fund.
    _refused_by(match, books, entry_id, role="operating_cash", fund_id=reserve_fund)
    # A receivable or payable line that calls itself `none` would escape the
    # rule that it names a unit or a vendor.
    _refused_by(match, books, entry_id, role="assessments_receivable", subledger="none")
    _refused_by(match, books, entry_id, role="operating_payable", subledger="none")
    # A cash line that calls itself an owner or vendor line, with the unit or
    # vendor that kind requires, would put cash in a sub-ledger.
    _refused_by(
        match,
        books,
        entry_id,
        role="operating_cash",
        subledger="owner",
        unit_id=unit_id,
    )
    _refused_by(
        match,
        books,
        entry_id,
        role="operating_cash",
        subledger="vendor",
        vendor_id=vendor_id,
    )
    _refused_by(match, books, entry_id, role="operating_cash", subledger="other")
    assert JournalLine.objects.filter(entry_id=entry_id).count() == 0

    # With each account's own fund and kind the lines are accepted.
    insert_balanced_pair(books, entry_id)
    check_constraints_now()


@pytest.mark.django_db
def test_owner_lines_name_a_unit_and_vendor_lines_a_vendor(
    world: World, books: Books
) -> None:
    """A receivable or prepaid line without a unit, a payable line without a
    vendor, and any other line with either are refused."""
    unit_id, vendor_id = world.company.unit_ids[0], world.company.vendor_id
    both = {"unit_id": unit_id, "vendor_id": vendor_id}
    entry_id = insert_entry(books, "2025-03-10", 3)
    unit_check = "journal_line_owner_has_unit_check"
    vendor_check = "journal_line_vendor_has_vendor_check"

    for role in ("assessments_receivable", "prepaid_assessments"):
        _refused_by(unit_check, books, entry_id, role=role)
        _refused_by(vendor_check, books, entry_id, role=role, **both)
    for role in ("operating_payable", "reserve_payable"):
        _refused_by(vendor_check, books, entry_id, role=role)
        _refused_by(unit_check, books, entry_id, role=role, **both)
    for role in ("operating_cash", "expense_plumbing", "due_to_reserve"):
        _refused_by(unit_check, books, entry_id, role=role, unit_id=unit_id)
        _refused_by(vendor_check, books, entry_id, role=role, vendor_id=vendor_id)

    # With the unit and the vendor where they belong, the lines are accepted.
    insert_line(books, entry_id, 1, "assessments_receivable", 300, unit_id=unit_id)
    insert_line(books, entry_id, 2, "prepaid_assessments", -100, unit_id=unit_id)
    insert_line(books, entry_id, 3, "operating_payable", -200, vendor_id=vendor_id)
    check_constraints_now()


@pytest.mark.django_db
def test_zero_amount_and_repeated_line_number_are_refused(books: Books) -> None:
    """A line of zero cents is refused, and so are a line number below 1 and
    a line number used twice in one entry."""
    entry_id = insert_entry(books, "2025-03-10", 2)
    _refused_by("journal_line_amount_cents_check", books, entry_id, amount_cents=0)
    _refused_by("journal_line_line_number_check", books, entry_id, line_number=0)
    insert_line(books, entry_id, 1, "expense_plumbing", 100)
    _refused_by("journal_line_entry_line_number_uniq", books, entry_id, line_number=1)
    insert_line(books, entry_id, 2, "operating_cash", -100)
    check_constraints_now()


# --- L2-8: the fence ---------------------------------------------------------


@pytest.mark.django_db
def test_another_companys_ledger_is_invisible_and_unwritable(
    world: World, books: Books, two_companies: TwoCompanies
) -> None:
    """With company A set, no ledger row of company B is visible, none can
    be changed, and no ledger row can be written under B's company id."""
    a, b = world.company, two_companies.b
    set_company(b.id)
    b_books = books_of(b.association_ids[0])
    b_rows = {
        table: run_sql(f"SELECT * FROM {table} ORDER BY id") for table in LEDGER_TABLES
    }
    assert all(b_rows.values())
    b_march = b_books.periods["2025-03"].id

    set_company(a.id)
    for table in LEDGER_TABLES:
        assert run_sql(f"SELECT 1 FROM {table} WHERE company_id = %s", [b.id]) == []
        seen = {row[0] for row in run_sql(f"SELECT company_id FROM {table}")}
        assert seen == {a.id}, table
    # Closing B's period touches no row.
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE ledger_period SET status = 'closed' WHERE id = %s", [b_march]
        )
        assert cursor.rowcount == 0

    # Writing under B's company id, with B's own rows or with A's.
    b_scope = [b.id, b.association_ids[0]]
    insert_period = (
        "INSERT INTO ledger_period (company_id, association_id, first_day, last_day) "
        "VALUES (%s, %s, '2026-01-01', '2026-01-31')"
    )
    insert_account = (
        "INSERT INTO ledger_account (company_id, association_id, fund_id, code, "
        "role, name, type, subledger) "
        "VALUES (%s, %s, %s, '9999', 'planted', 'Planted', 'asset', 'none')"
    )
    planted: list[tuple[str, list[Any]]] = [
        (insert_period, b_scope),
        (insert_period, [b.id, a.association_ids[0]]),
        (insert_account, [*b_scope, b_books.accounts["operating_cash"].fund_id]),
        (
            insert_account,
            [b.id, a.association_ids[0], books.accounts["operating_cash"].fund_id],
        ),
    ]
    for sql, params in planted:
        with (
            pytest.raises(ProgrammingError, match="row-level security"),
            transaction.atomic(),
        ):
            run_sql(sql, params)
    # An entry under B's company id is stopped even earlier: its period is
    # not visible to the trigger.
    with pytest.raises(ProgrammingError), transaction.atomic():
        insert_entry(
            b_books,
            "2025-03-10",
            2,
            company_id=b.id,
            association_id=b.association_ids[0],
        )
    with (
        pytest.raises(ProgrammingError, match="row-level security"),
        transaction.atomic(),
    ):
        insert_line(
            books,
            JournalEntry.objects.filter(kind="general").get().id,
            3,
            "operating_cash",
            100,
            company_id=b.id,
        )

    set_company(b.id)
    assert b_rows == {
        table: run_sql(f"SELECT * FROM {table} ORDER BY id") for table in LEDGER_TABLES
    }


# --- Rule 7 and the entry's own columns --------------------------------------


@pytest.mark.django_db
def test_entry_records_who_through_what_and_when(books: Books) -> None:
    """An entry without an actor type, a command name or a request id is
    refused, as is an unknown actor type or kind, an empty memo and a memo of
    201 characters; posted_at is filled in by the database."""
    for column in ("actor_type", "command_name", "request_id", "memo", "kind"):
        missing: dict[str, Any] = {column: None}
        with pytest.raises(IntegrityError) as error, transaction.atomic():
            insert_entry(books, "2025-03-10", 2, **missing)
        assert _column(error.value) == column
    for column, value, constraint in (
        ("actor_type", "owner", "journal_entry_actor_type_check"),
        ("kind", "adjustment", "journal_entry_kind_check"),
        ("memo", "", "journal_entry_memo_check"),
        ("memo", "m" * 201, "journal_entry_memo_check"),
    ):
        wrong: dict[str, Any] = {column: value}
        with pytest.raises(IntegrityError) as error, transaction.atomic():
            insert_entry(books, "2025-03-10", 2, **wrong)
        assert _constraint(error.value) == constraint

    entry_id = insert_entry(books, "2025-03-10", 2, memo="m" * 200)
    insert_balanced_pair(books, entry_id)
    check_constraints_now()
    entry = JournalEntry.objects.get(pk=entry_id)
    assert entry.posted_at is not None
    assert (entry.actor_type, entry.actor_id, entry.command_name) == (
        "system",
        None,
        "raw_sql",
    )


@pytest.mark.django_db
def test_an_entry_is_reversed_once_and_inside_its_association(
    world: World, books: Books
) -> None:
    """Two entries cannot name the same entry as the one they reverse, and
    an entry cannot reverse an entry of another association."""
    original = JournalEntry.objects.filter(kind="general").get()
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert_entry(
            books, "2025-03-10", 2, kind="reversal", reverses_entry_id=original.id
        )
    assert _constraint(error.value) == "journal_entry_reverses_entry_uniq"

    other_books = new_books(world.admin)
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert_entry(
            other_books,
            "2025-03-10",
            2,
            kind="reversal",
            reverses_entry_id=JournalEntry.objects.filter(kind="opening").get().id,
        )
    assert (
        _constraint(error.value) == "journal_entry_reverses_entry_id_same_association"
    )
