"""The two budget tables in the database itself (L8-7): they are
append-only for every role, they are fenced, an association has one budget
for a fiscal year and a budget one line for an account and a month, and
their columns and references keep a row well formed and inside one
association. Checked with rows written by raw SQL, around the command.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import DatabaseError, IntegrityError, ProgrammingError, transaction

from actions.tests.world import World
from conftest import TwoCompanies
from ledger.models import Account, Budget, BudgetLine
from ledger.tests.books import Books, books_of, new_books, run_sql
from ledger.tests.budgeting import (
    BUDGET_TABLES,
    insert_budget,
    insert_budget_line,
    raw_budget,
)
from tenancy.context import set_company

MODELS = (Budget, BudgetLine)
# Rows the owner-role test makes for itself: the owner alias cannot see what
# the default connection has not committed.
OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000d8")


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def _current_user(using: str = "default") -> str:
    ((user,),) = run_sql("SELECT current_user", using=using)
    return str(user)


def _rows(using: str = "default") -> dict[str, list[tuple[Any, ...]]]:
    return {
        table: run_sql(f"SELECT * FROM {table} ORDER BY id", using=using)
        for table in BUDGET_TABLES
    }


def _refused(constraint: str, insert: Any, *arguments: Any, **columns: Any) -> None:
    """The insert is refused by the constraint with that name, and leaves
    the transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert(*arguments, **columns)
    assert _constraint(error.value) == constraint, (constraint, arguments, columns)


# --- Append-only, and rows outside the rules -----------------------------------


@pytest.mark.django_db
def test_budget_tables_refuse_changes(world: World, books: Books) -> None:
    """protects=an adopted budget cannot be changed or damaged through the
    database;
    fails_when=an update, a delete, a truncate or a row outside the rules
    is accepted;
    no_claim=the owner role can still drop a trigger.
    """
    assert _current_user() == "homeagent_app"
    stored = _rows()
    # The fixture's budget: one row and 24 lines.
    assert [len(rows) for rows in stored.values()] == [1, 24]
    attempts = [
        "UPDATE ledger_budget SET adopted_on = '2025-06-30'",
        "UPDATE ledger_budget SET first_month = '2026-01-01'",
        "UPDATE ledger_budget SET created_at = now()",
        "DELETE FROM ledger_budget",
        "TRUNCATE ledger_budget",
        "TRUNCATE ledger_budget CASCADE",
        "UPDATE ledger_budget_line SET amount_cents = 1",
        "UPDATE ledger_budget_line SET month = '2025-12-01'",
        "DELETE FROM ledger_budget_line",
        "DELETE FROM ledger_budget_line WHERE amount_cents = 50000",
        "TRUNCATE ledger_budget_line",
        "TRUNCATE ledger_budget, ledger_budget_line",
    ]
    for sql in attempts:
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            run_sql(sql)
    for model in MODELS:
        with pytest.raises(ProgrammingError), transaction.atomic():
            model._default_manager.update(association_id=uuid4())
    # Nothing references a line, so the ORM gets as far as the database.
    with pytest.raises(ProgrammingError), transaction.atomic():
        BudgetLine.objects.all().delete()
    assert _rows() == stored

    # Rows outside the rules, on books of their own. Each insert differs
    # from one that is accepted in the one thing that is wrong with it.
    mine = new_books(world.admin)
    budget = insert_budget(mine, "2026-01-01")
    line = ("2026-01-01", "expense_landscaping")
    insert_budget_line(mine, budget, *line, "2026-01-01", 700)
    # A second budget for one association and first month, whatever else it
    # holds; another year is accepted.
    _refused(
        "ledger_budget_association_first_month_uniq",
        insert_budget,
        mine,
        "2026-01-01",
        adopted_on="2026-03-31",
        adopted_by_type="staff",
        adopted_by_id=world.staff_ids["admin"],
    )
    next_year = insert_budget(mine, "2027-01-01")
    # A budget whose first month is not the first of a month.
    for day in ("2028-01-02", "2028-01-31"):
        _refused("ledger_budget_first_month_check", insert_budget, mine, day)
    # A line whose month is before its budget's first month, one exactly
    # twelve months after it, and one that is not the first of a month. The
    # first month and the eleventh month after it are accepted.
    for month in ("2025-12-01", "2027-01-01", "2026-02-02", "2026-12-31"):
        _refused(
            "ledger_budget_line_month_check",
            insert_budget_line,
            mine,
            budget,
            "2026-01-01",
            "expense_pool",
            month,
        )
    insert_budget_line(mine, budget, "2026-01-01", "expense_pool", "2026-01-01")
    insert_budget_line(mine, budget, "2026-01-01", "expense_pool", "2026-12-01")
    # A second line for one account and month, whatever its amount; the
    # same month under another account, and under another budget, is not
    # one.
    _refused(
        "ledger_budget_line_budget_account_month_uniq",
        insert_budget_line,
        mine,
        budget,
        *line,
        "2026-01-01",
        701,
    )
    insert_budget_line(mine, budget, "2026-01-01", "expense_plumbing", "2026-01-01")
    insert_budget_line(
        mine, next_year, "2027-01-01", "expense_landscaping", "2027-01-01"
    )
    # A line naming an account of another association of the same company.
    assert books.association_id != mine.association_id
    _refused(
        "ledger_budget_line_account_id_same_association",
        insert_budget_line,
        mine,
        budget,
        "2026-01-01",
        "expense_tree_service",
        "2026-01-01",
        account_id=books.accounts["expense_tree_service"].id,
    )
    # A negative amount, and one above the largest a month may hold; zero
    # and that largest are accepted.
    for cents in (-1, 10**12 + 1):
        _refused(
            "ledger_budget_line_amount_cents_check",
            insert_budget_line,
            mine,
            budget,
            "2026-01-01",
            "expense_hvac",
            "2026-01-01",
            cents,
        )
    insert_budget_line(mine, budget, "2026-01-01", "expense_hvac", "2026-01-01", 0)
    insert_budget_line(mine, budget, "2026-01-01", "expense_hvac", "2026-02-01", 10**12)
    assert Budget.objects.filter(association_id=mine.association_id).count() == 2
    assert BudgetLine.objects.filter(association_id=mine.association_id).count() == 7


def _owner_budget() -> dict[str, UUID]:
    """A company with one budget of one line, written through the owner
    alias. Returns the id of the row in each of the two tables."""
    set_company(OWNER_COMPANY, using="owner")

    def one(sql: str, params: list[Any]) -> UUID:
        ((value,),) = run_sql(sql, params, using="owner")
        assert isinstance(value, UUID)
        return value

    run_sql(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Budget Management')",
        [OWNER_COMPANY],
        using="owner",
    )
    association_id = one(
        "INSERT INTO association (company_id, name, kind, state) "
        "VALUES (%s, 'Owner Budget Association', 'hoa', 'TX') RETURNING id",
        [OWNER_COMPANY],
    )
    scope = [OWNER_COMPANY, association_id]
    fund_id = one(
        "INSERT INTO ledger_fund (company_id, association_id, code, name) "
        "VALUES (%s, %s, 'operating', 'Operating fund') RETURNING id",
        scope,
    )
    account_id = one(
        "INSERT INTO ledger_account (company_id, association_id, fund_id, code, "
        "role, name, type, subledger) VALUES (%s, %s, %s, '4000', "
        "'operating_assessment_revenue', 'Assessments', 'revenue', 'none') "
        "RETURNING id",
        [*scope, fund_id],
    )
    # The same shape the raw-SQL helpers take for the default connection.
    books = Books(
        OWNER_COMPANY,
        association_id,
        {"operating_assessment_revenue": Account(id=account_id)},
        {},
    )
    budget = insert_budget(books, "2026-01-01", using="owner")
    line = insert_budget_line(
        books,
        budget,
        "2026-01-01",
        "operating_assessment_revenue",
        "2026-03-01",
        using="owner",
    )
    return {"ledger_budget": budget, "ledger_budget_line": line}


@pytest.mark.django_db(databases=["default", "owner"])
def test_budget_rows_cannot_be_changed_by_the_owner_role() -> None:
    """The owner role, which holds every privilege, is refused an `UPDATE`
    and a `DELETE` on each of the two budget tables by their triggers."""
    row_ids = _owner_budget()
    assert _current_user("owner") == "homeagent_owner"
    assert set(row_ids) == set(BUDGET_TABLES)
    stored = _rows("owner")
    assert all(len(rows) == 1 for rows in stored.values())
    for table, row_id in row_ids.items():
        for sql in (
            f"UPDATE {table} SET created_at = now() WHERE id = %s",
            f"UPDATE {table} SET association_id = association_id WHERE id = %s",
            f"DELETE FROM {table} WHERE id = %s",
        ):
            with (
                pytest.raises(ProgrammingError, match=f"{table} is append-only"),
                transaction.atomic(using="owner"),
            ):
                run_sql(sql, [row_id], using="owner")
        # The statements did find a row: with nothing to touch they pass,
        # because a row-level trigger fires once per row.
        assert run_sql(f"DELETE FROM {table} WHERE id = %s", [uuid4()], "owner") == []
    for sql in (
        "UPDATE ledger_budget SET adopted_on = '2026-06-30'",
        "UPDATE ledger_budget_line SET amount_cents = 1",
    ):
        with (
            pytest.raises(ProgrammingError, match="is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")
    assert _rows("owner") == stored


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_truncate_the_budget_tables() -> None:
    """The owner role is refused a `TRUNCATE` of each of the two tables by
    its own trigger. The two together, with and without `CASCADE`, are
    refused by the trigger on `ledger_budget`, the first table named: that
    proves that trigger, and not only the reference to the table."""
    # No fixture and no insert in this test, for the reason given in
    # test_owner_role_cannot_truncate_the_journal.
    assert _current_user("owner") == "homeagent_owner"
    for sql, table in (
        ("TRUNCATE ledger_budget, ledger_budget_line", "ledger_budget"),
        ("TRUNCATE ledger_budget, ledger_budget_line CASCADE", "ledger_budget"),
        ("TRUNCATE ledger_budget CASCADE", "ledger_budget"),
        ("TRUNCATE ledger_budget_line", "ledger_budget_line"),
        ("TRUNCATE ledger_budget_line CASCADE", "ledger_budget_line"),
        ("TRUNCATE ledger_budget_line, ledger_budget", "ledger_budget_line"),
    ):
        with (
            pytest.raises(ProgrammingError, match=f"{table} is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")
    # On its own, ledger_budget is refused before its trigger is asked: the
    # lines reference it.
    with pytest.raises(DatabaseError) as error, transaction.atomic(using="owner"):
        run_sql("TRUNCATE ledger_budget", using="owner")
    assert "append-only" not in str(error.value)


@pytest.mark.django_db
def test_budget_triggers_and_privileges_exist() -> None:
    """Each of the two tables has its two append-only triggers, enabled,
    and the app role holds SELECT and INSERT on it and nothing else."""
    triggers = run_sql(
        "SELECT tgrelid::regclass::text, tgname, tgenabled, p.proname "
        "FROM pg_trigger t JOIN pg_proc p ON p.oid = t.tgfoid "
        "WHERE tgrelid::regclass::text = ANY(%s) AND NOT tgisinternal "
        "ORDER BY 1, 2",
        [list(BUDGET_TABLES)],
    )
    assert triggers == [
        (table, f"{table}_{suffix}", "O", "ledger_append_only")
        for table in sorted(BUDGET_TABLES)
        for suffix in ("immutable", "no_truncate")
    ]
    grants: dict[str, list[str]] = {table: [] for table in BUDGET_TABLES}
    for table, privilege in run_sql(
        "SELECT table_name, privilege_type FROM information_schema.role_table_grants "
        "WHERE table_name = ANY(%s) AND grantee = 'homeagent_app' ORDER BY 1, 2",
        [list(BUDGET_TABLES)],
    ):
        grants[table].append(privilege)
    assert grants == {table: ["INSERT", "SELECT"] for table in BUDGET_TABLES}


# --- The fence ----------------------------------------------------------------


@pytest.mark.django_db
def test_another_companys_budgets_are_invisible_and_unwritable(
    world: World, two_companies: TwoCompanies
) -> None:
    """With company A set, no budget row of company B is visible, none can
    be written under B's company id, and a row of A cannot name an
    association, a budget or an account of B."""
    a, b = world.company, two_companies.b
    set_company(b.id)
    theirs = books_of(b.association_ids[0])
    their_budget = Budget.objects.get()
    assert [len(rows) for rows in _rows().values()] == [1, 24]

    set_company(a.id)
    mine = books_of(a.association_ids[0])
    my_budget = Budget.objects.get()
    for table, count in zip(BUDGET_TABLES, (1, 24), strict=True):
        assert run_sql(f"SELECT 1 FROM {table} WHERE company_id = %s", [b.id]) == []
        seen = [row[0] for row in run_sql(f"SELECT company_id FROM {table}")]
        assert seen == [a.id] * count, table
    for model in MODELS:
        assert not model._default_manager.filter(company_id=b.id).exists()
    assert not Budget.objects.filter(pk=their_budget.id).exists()

    # Under B's company id, with B's own rows: the fence refuses the insert.
    for insert, arguments in (
        (insert_budget, (theirs, "2026-01-01")),
        (
            insert_budget_line,
            (theirs, their_budget.id, "2025-01-01", "expense_pool", "2025-01-01"),
        ),
    ):
        with (
            pytest.raises(ProgrammingError, match="row-level security"),
            transaction.atomic(),
        ):
            insert(*arguments)

    # Under A's company id, naming one row of B: the composite references
    # refuse it, though a plain foreign key would not.
    _refused(
        "ledger_budget_association_id_same_company",
        insert_budget,
        mine,
        "2026-01-01",
        association_id=b.association_ids[0],
    )
    _refused(
        "ledger_budget_line_association_id_same_company",
        insert_budget_line,
        mine,
        my_budget.id,
        "2025-01-01",
        "expense_pool",
        "2025-01-01",
        association_id=b.association_ids[0],
    )
    _refused(
        "ledger_budget_line_budget_id_same_company",
        insert_budget_line,
        mine,
        their_budget.id,
        "2025-01-01",
        "expense_pool",
        "2025-01-01",
    )
    _refused(
        "ledger_budget_line_account_id_same_company",
        insert_budget_line,
        mine,
        my_budget.id,
        "2025-01-01",
        "expense_pool",
        "2025-01-01",
        account_id=theirs.accounts["expense_pool"].id,
    )
    # The same line with A's own rows is accepted, so each refusal above is
    # the one reference to B and nothing else.
    insert_budget_line(mine, my_budget.id, "2025-01-01", "expense_pool", "2025-01-01")

    set_company(b.id)
    assert [len(rows) for rows in _rows().values()] == [1, 24]


# --- Columns and references ---------------------------------------------------


@pytest.mark.django_db
def test_a_budget_line_stays_inside_its_budget(world: World, books: Books) -> None:
    """A line cannot name a budget of another association, nor carry a
    first month that is not its budget's: so the months a line may hold are
    always the twelve of its own budget's year."""
    mine = new_books(world.admin)
    budget = insert_budget(mine, "2026-01-01")
    fixture_budget = Budget.objects.get(association_id=books.association_id)
    # A budget of another association of the same company.
    _refused(
        "ledger_budget_line_budget_id_same_association",
        insert_budget_line,
        mine,
        fixture_budget.id,
        "2025-01-01",
        "expense_pool",
        "2025-01-01",
    )
    # The budget's own id with another year's first month, which would let
    # a line of 2027 into a budget for 2026.
    _refused(
        "ledger_budget_line_budget_id_same_association",
        insert_budget_line,
        mine,
        budget,
        "2027-01-01",
        "expense_pool",
        "2027-03-01",
    )
    insert_budget_line(mine, budget, "2026-01-01", "expense_pool", "2026-03-01")
    assert BudgetLine.objects.filter(budget_id=budget).count() == 1


@pytest.mark.django_db
def test_a_budget_names_who_adopted_it(world: World) -> None:
    """A budget's actor is a staff member, an agent or the system, and has
    an id exactly when it is not the system."""
    mine = new_books(world.admin)
    admin_id = world.staff_ids["admin"]
    _refused(
        "ledger_budget_adopted_by_type_check",
        insert_budget,
        mine,
        "2026-01-01",
        adopted_by_type="board",
        adopted_by_id=admin_id,
    )
    _refused(
        "ledger_budget_adopted_by_id_check",
        insert_budget,
        mine,
        "2026-01-01",
        adopted_by_type="staff",
    )
    _refused(
        "ledger_budget_adopted_by_id_check",
        insert_budget,
        mine,
        "2026-01-01",
        adopted_by_id=admin_id,
    )
    insert_budget(mine, "2026-01-01")
    insert_budget(mine, "2027-01-01", adopted_by_type="staff", adopted_by_id=admin_id)
    insert_budget(
        mine,
        "2028-01-01",
        adopted_by_type="agent",
        adopted_by_id=world.company.agent_id,
    )
    assert Budget.objects.filter(association_id=mine.association_id).count() == 3


@pytest.mark.django_db
def test_a_sound_budget_written_by_raw_sql_is_accepted(world: World) -> None:
    """The helper the check tests build on writes what the command would:
    a budget and twelve lines, which the database accepts."""
    mine = new_books(world.admin)
    budget = raw_budget(mine, "2026-01")
    assert BudgetLine.objects.filter(budget_id=budget).count() == 12
    # A year that starts in another month runs into the next calendar year.
    july = raw_budget(mine, "2026-07", role="expense_pool")
    months = list(
        BudgetLine.objects.filter(budget_id=july)
        .order_by("month")
        .values_list("month", flat=True)
    )
    assert (months[0].isoformat(), months[-1].isoformat()) == (
        "2026-07-01",
        "2027-06-01",
    )
