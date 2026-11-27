"""The table of closed fiscal years in the database itself (L9-11 of
docs/specs/m1-9-year-end.md): it is append-only for every role, it is
fenced, an association closes a fiscal year once and an entry closes one
year, and its columns and references keep a row well formed and inside one
association. And the journal takes the eleventh kind of entry, `year_end`.
Checked with rows written by raw SQL, around the command.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import IntegrityError, ProgrammingError, transaction

from actions.tests.world import World
from conftest import TwoCompanies
from ledger.models import ENTRY_KINDS, FiscalYearClose, JournalEntry
from ledger.tests.books import (
    Books,
    books_of,
    check_constraints_now,
    insert_entry,
    insert_line,
    new_books,
    run_sql,
)
from ledger.tests.reporting import general_entry
from ledger.tests.year_end import TABLE, insert_year, open_year
from tenancy.context import set_company

# Rows the owner-role test makes for itself: the owner alias cannot see what
# the default connection has not committed.
OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000e9")


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def _current_user(using: str = "default") -> str:
    ((user,),) = run_sql("SELECT current_user", using=using)
    return str(user)


def _rows(using: str = "default") -> list[tuple[Any, ...]]:
    return run_sql(f"SELECT * FROM {TABLE} ORDER BY id", using=using)


def _refused(constraint: str, insert: Any, *arguments: Any, **columns: Any) -> None:
    """The insert is refused by the constraint with that name, and leaves
    the transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert(*arguments, **columns)
    assert _constraint(error.value) == constraint, (constraint, arguments, columns)


# --- Append-only, and rows outside the rules -----------------------------------


@pytest.mark.django_db
def test_year_close_table_refuses_changes(world: World, books: Books) -> None:
    """protects=a closed year cannot be changed or damaged through the
    database;
    fails_when=an update, a delete, a truncate or a row outside the rules
    is accepted;
    no_claim=the owner role can still drop a trigger.
    """
    assert _current_user() == "homeagent_app"
    stored = _rows()
    # The fixture's one closed year, of its second association.
    assert len(stored) == 1
    attempts = [
        "UPDATE ledger_fiscal_year_close SET last_day = '2025-12-31'",
        "UPDATE ledger_fiscal_year_close SET closing_entry_id = NULL",
        "UPDATE ledger_fiscal_year_close SET created_at = now()",
        (
            "UPDATE ledger_fiscal_year_close SET closed_by_type = 'system', "
            "closed_by_id = NULL"
        ),
        "DELETE FROM ledger_fiscal_year_close",
        "DELETE FROM ledger_fiscal_year_close WHERE first_month = '2024-02-01'",
        "TRUNCATE ledger_fiscal_year_close",
        "TRUNCATE ledger_fiscal_year_close CASCADE",
    ]
    for sql in attempts:
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            run_sql(sql)
    with pytest.raises(ProgrammingError), transaction.atomic():
        FiscalYearClose.objects.update(association_id=uuid4())
    # Nothing references a closed year, so the ORM gets as far as the
    # database.
    with pytest.raises(ProgrammingError), transaction.atomic():
        FiscalYearClose.objects.all().delete()
    assert _rows() == stored

    # Rows outside the rules, on books of their own. Each insert differs
    # from one that is accepted in the one thing that is wrong with it.
    mine = new_books(world.admin)
    insert_year(mine, "2025-01-01")
    # A second row for one association and first month, whatever else it
    # holds; another year is accepted.
    _refused(
        "ledger_fiscal_year_close_association_first_month_uniq",
        insert_year,
        mine,
        "2025-01-01",
        closed_by_type="staff",
        closed_by_id=world.staff_ids["admin"],
    )
    insert_year(mine, "2026-01-01")
    # A first month that is not the first of a month, with the last day the
    # rule gives it.
    for day, last_day in (("2027-01-02", "2028-01-01"), ("2027-01-31", "2028-01-30")):
        _refused(
            "ledger_fiscal_year_close_first_month_check",
            insert_year,
            mine,
            day,
            last_day,
        )
    # A last day that is not the day before one year later: a day short, a
    # day long, a month, and two years.
    for last_day in ("2027-12-30", "2028-01-01", "2027-01-31", "2028-12-31"):
        _refused(
            "ledger_fiscal_year_close_last_day_check",
            insert_year,
            mine,
            "2027-01-01",
            last_day,
        )
    insert_year(mine, "2027-01-01", "2027-12-31")
    # A year that ends in a February of 29 days.
    _refused(
        "ledger_fiscal_year_close_last_day_check",
        insert_year,
        mine,
        "2031-03-01",
        "2032-02-28",
    )
    insert_year(mine, "2031-03-01", "2032-02-29")

    # A closing entry of another association of the same company.
    theirs = JournalEntry.objects.filter(association_id=books.association_id).first()
    assert theirs is not None and books.association_id != mine.association_id
    _refused(
        "ledger_fiscal_year_close_closing_entry_id_same_association",
        insert_year,
        mine,
        "2028-01-01",
        closing_entry_id=theirs.id,
    )
    # A second row with the same closing entry; the same entry once, and
    # two rows with none, are accepted.
    entry_id = general_entry(
        world.admin, mine, "2025-05-05", "expense_pool", "operating_cash", 10
    )
    insert_year(mine, "2028-01-01", closing_entry_id=entry_id)
    _refused(
        "ledger_fiscal_year_close_closing_entry_uniq",
        insert_year,
        mine,
        "2029-01-01",
        closing_entry_id=entry_id,
    )
    insert_year(mine, "2029-01-01")
    assert FiscalYearClose.objects.filter(
        association_id=mine.association_id
    ).count() == (6)
    assert (
        FiscalYearClose.objects.filter(
            association_id=mine.association_id, closing_entry__isnull=True
        ).count()
        == 5
    )


def _owner_year() -> UUID:
    """A company with one association and one closed year with no closing
    entry, written through the owner alias. Returns the row's id."""
    set_company(OWNER_COMPANY, using="owner")
    run_sql(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Year End Management')",
        [OWNER_COMPANY],
        using="owner",
    )
    ((association_id,),) = run_sql(
        "INSERT INTO association (company_id, name, kind, state) "
        "VALUES (%s, 'Owner Year End Association', 'hoa', 'TX') RETURNING id",
        [OWNER_COMPANY],
        using="owner",
    )
    # The same shape the raw-SQL helper takes for the default connection.
    books = Books(OWNER_COMPANY, association_id, {}, {})
    return insert_year(books, "2025-01-01", using="owner")


@pytest.mark.django_db(databases=["default", "owner"])
def test_closed_years_cannot_be_changed_by_the_owner_role() -> None:
    """The owner role, which holds every privilege, is refused an `UPDATE`
    and a `DELETE` on the table by its trigger."""
    row_id = _owner_year()
    assert _current_user("owner") == "homeagent_owner"
    stored = _rows("owner")
    assert len(stored) == 1
    for sql in (
        f"UPDATE {TABLE} SET created_at = now() WHERE id = %s",
        f"UPDATE {TABLE} SET association_id = association_id WHERE id = %s",
        f"UPDATE {TABLE} SET closing_entry_id = NULL WHERE id = %s",
        f"DELETE FROM {TABLE} WHERE id = %s",
    ):
        with (
            pytest.raises(ProgrammingError, match=f"{TABLE} is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, [row_id], using="owner")
    # The statements did find a row: with nothing to touch they pass,
    # because a row-level trigger fires once per row.
    assert run_sql(f"DELETE FROM {TABLE} WHERE id = %s", [uuid4()], "owner") == []
    with (
        pytest.raises(ProgrammingError, match=f"{TABLE} is append-only"),
        transaction.atomic(using="owner"),
    ):
        run_sql(f"UPDATE {TABLE} SET last_day = '2026-12-31'", using="owner")
    assert _rows("owner") == stored


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_truncate_the_closed_years() -> None:
    """The owner role is refused a `TRUNCATE` of the table, with and without
    `CASCADE`, by the table's own trigger, in the words
    `ledger_fiscal_year_close is append-only`."""
    # No fixture and no insert in this test, for the reason given in
    # test_owner_role_cannot_truncate_the_journal.
    assert _current_user("owner") == "homeagent_owner"
    for sql in (
        "TRUNCATE ledger_fiscal_year_close",
        "TRUNCATE ledger_fiscal_year_close CASCADE",
        "TRUNCATE ledger_fiscal_year_close RESTART IDENTITY",
    ):
        with (
            pytest.raises(
                ProgrammingError, match="ledger_fiscal_year_close is append-only"
            ),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")
    # The journal with everything that references it, this table among
    # them, is refused by a trigger as well.
    with (
        pytest.raises(ProgrammingError, match="is append-only"),
        transaction.atomic(using="owner"),
    ):
        run_sql("TRUNCATE journal_entry CASCADE", using="owner")


@pytest.mark.django_db
def test_year_close_triggers_and_privileges_exist() -> None:
    """The table has its two append-only triggers, enabled, and the app
    role holds SELECT and INSERT on it and nothing else."""
    triggers = run_sql(
        "SELECT tgrelid::regclass::text, tgname, tgenabled, p.proname "
        "FROM pg_trigger t JOIN pg_proc p ON p.oid = t.tgfoid "
        "WHERE tgrelid::regclass::text = %s AND NOT tgisinternal "
        "ORDER BY 1, 2",
        [TABLE],
    )
    assert triggers == [
        (TABLE, f"{TABLE}_{suffix}", "O", "ledger_append_only")
        for suffix in ("immutable", "no_truncate")
    ]
    grants = [
        privilege
        for (privilege,) in run_sql(
            "SELECT privilege_type FROM information_schema.role_table_grants "
            "WHERE table_name = %s AND grantee = 'homeagent_app' ORDER BY 1",
            [TABLE],
        )
    ]
    assert grants == ["INSERT", "SELECT"]


# --- The fence ----------------------------------------------------------------


@pytest.mark.django_db
def test_another_companys_closed_years_are_invisible_and_unwritable(
    world: World, two_companies: TwoCompanies
) -> None:
    """With company A set, no closed year of company B is visible, none can
    be written under B's company id, and a row of A cannot name an
    association or an entry of B."""
    a, b = world.company, two_companies.b
    set_company(b.id)
    theirs = books_of(b.association_ids[1])
    their_year = FiscalYearClose.objects.get()
    assert their_year.closing_entry_id is not None
    # An entry of B that closes no year: the one that recorded its interest.
    their_entry = JournalEntry.objects.get(
        association_id=b.association_ids[1], kind="bank_item"
    )
    assert len(_rows()) == 1

    set_company(a.id)
    mine = books_of(a.association_ids[0])
    assert run_sql(f"SELECT 1 FROM {TABLE} WHERE company_id = %s", [b.id]) == []
    assert [row[0] for row in run_sql(f"SELECT company_id FROM {TABLE}")] == [a.id]
    assert not FiscalYearClose.objects.filter(company_id=b.id).exists()
    assert not FiscalYearClose.objects.filter(pk=their_year.id).exists()

    # Under B's company id, with B's own rows: the fence refuses the insert.
    with (
        pytest.raises(ProgrammingError, match="row-level security"),
        transaction.atomic(),
    ):
        insert_year(theirs, "2026-02-01")
    # Under A's company id, naming one row of B: the composite references
    # refuse it, though a plain foreign key would not.
    _refused(
        "ledger_fiscal_year_close_association_id_same_company",
        insert_year,
        mine,
        "2025-01-01",
        association_id=b.association_ids[1],
    )
    _refused(
        "ledger_fiscal_year_close_closing_entry_id_same_company",
        insert_year,
        mine,
        "2025-01-01",
        closing_entry_id=their_entry.id,
    )
    # B's closing entry is refused as well, by whichever rule is asked
    # first: an entry closes one year, in any company.
    with pytest.raises(IntegrityError), transaction.atomic():
        insert_year(mine, "2025-01-01", closing_entry_id=their_year.closing_entry_id)
    # The same row with A's own association and no entry is accepted, so
    # each refusal above is the one reference to B and nothing else.
    insert_year(mine, "2025-01-01")

    set_company(b.id)
    assert [row[0] for row in _rows()] == [their_year.id]


# --- Columns ------------------------------------------------------------------


@pytest.mark.django_db
def test_a_closed_year_names_who_closed_it(world: World) -> None:
    """A closed year's actor is a staff member, an agent or the system, and
    has an id exactly when it is not the system."""
    mine = new_books(world.admin)
    admin_id = world.staff_ids["admin"]
    _refused(
        "ledger_fiscal_year_close_closed_by_type_check",
        insert_year,
        mine,
        "2025-01-01",
        closed_by_type="board",
        closed_by_id=admin_id,
    )
    _refused(
        "ledger_fiscal_year_close_closed_by_id_check",
        insert_year,
        mine,
        "2025-01-01",
        closed_by_type="staff",
    )
    _refused(
        "ledger_fiscal_year_close_closed_by_id_check",
        insert_year,
        mine,
        "2025-01-01",
        closed_by_id=admin_id,
    )
    insert_year(mine, "2025-01-01")
    insert_year(mine, "2026-01-01", closed_by_type="staff", closed_by_id=admin_id)
    insert_year(
        mine,
        "2027-01-01",
        closed_by_type="agent",
        closed_by_id=world.company.agent_id,
    )
    assert (
        FiscalYearClose.objects.filter(association_id=mine.association_id).count() == 3
    )


@pytest.mark.django_db
def test_the_journal_takes_the_year_end_kind(world: World) -> None:
    """`journal_entry_kind_check` allows `year_end` beside the ten kinds
    before it, and no other."""
    assert ENTRY_KINDS[-1] == "year_end"
    assert len(ENTRY_KINDS) == len(set(ENTRY_KINDS)) == 11
    mine = new_books(world.admin)
    open_year(world.admin, mine.association_id, "2026-01")
    mine = books_of(mine.association_id)
    entry_id = insert_entry(mine, "2026-01-01", 2, kind="year_end")
    insert_line(mine, entry_id, 1, "operating_assessment_revenue", 10)
    insert_line(mine, entry_id, 2, "operating_fund_balance", -10)
    check_constraints_now()
    for kind in ("closing", "year_close", "YEAR_END", ""):
        with pytest.raises(IntegrityError) as error, transaction.atomic():
            insert_entry(mine, "2026-01-01", 2, kind=kind)
        assert _constraint(error.value) == "journal_entry_kind_check", kind
    # Each of the eleven is accepted.
    for number, kind in enumerate(ENTRY_KINDS):
        entry_id = insert_entry(mine, "2026-01-02", 2, kind=kind)
        insert_line(mine, entry_id, 1, "expense_pool", 10 + number)
        insert_line(mine, entry_id, 2, "operating_cash", -10 - number)
    check_constraints_now()
    assert JournalEntry.objects.filter(association_id=mine.association_id).count() == 12
