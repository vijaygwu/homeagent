"""The stored balances in the database itself (L4-6): `period_balance` is
append-only for every role, it is fenced, and its columns and references
keep a balance well formed and inside one association. Checked with rows
written by raw SQL, around the command.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import DatabaseError, IntegrityError, ProgrammingError, transaction

from actions.tests.world import World
from conftest import TwoCompanies
from ledger.models import PeriodBalance
from ledger.tests.books import Books, books_of, run_sql
from ledger.tests.closing import insert_balance
from tenancy.context import set_company

# Rows the owner-role test makes for itself: the owner alias cannot see what
# the default connection has not committed.
OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000d4")


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def _current_user(using: str = "default") -> str:
    ((user,),) = run_sql("SELECT current_user", using=using)
    return str(user)


def _balances(using: str = "default") -> list[tuple[Any, ...]]:
    return run_sql("SELECT * FROM period_balance ORDER BY id", using=using)


# --- Append-only --------------------------------------------------------------


@pytest.mark.django_db
def test_stored_balances_cannot_be_changed_by_the_app_role(books: Books) -> None:
    """The app role cannot `UPDATE`, `DELETE` or `TRUNCATE` a stored balance,
    by raw SQL or through the ORM."""
    assert _current_user() == "homeagent_app"
    stored = _balances()
    # The fixture closed January of the company's second association.
    assert len(stored) == 26
    for sql in (
        "UPDATE period_balance SET closing_cents = 1, debit_cents = 1",
        "UPDATE period_balance SET created_at = now()",
        "DELETE FROM period_balance",
        "TRUNCATE period_balance",
        "TRUNCATE period_balance CASCADE",
    ):
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            run_sql(sql)
    with pytest.raises(ProgrammingError), transaction.atomic():
        PeriodBalance.objects.update(opening_cents=0)
    with pytest.raises(ProgrammingError), transaction.atomic():
        PeriodBalance.objects.all().delete()
    assert _balances() == stored


def _owner_balance() -> UUID:
    """A company with one account, one period and one stored balance,
    written through the owner alias. Returns the balance's id."""
    set_company(OWNER_COMPANY, using="owner")

    def one(sql: str, params: list[Any]) -> UUID:
        ((value,),) = run_sql(sql, params, using="owner")
        assert isinstance(value, UUID)
        return value

    run_sql(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Balances Management')",
        [OWNER_COMPANY],
        using="owner",
    )
    association_id = one(
        "INSERT INTO association (company_id, name, kind, state) "
        "VALUES (%s, 'Owner Balances Association', 'hoa', 'TX') RETURNING id",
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
        "role, name, type, subledger) VALUES (%s, %s, %s, '1000', "
        "'operating_cash', 'Operating cash', 'asset', 'none') RETURNING id",
        [*scope, fund_id],
    )
    period_id = one(
        "INSERT INTO ledger_period (company_id, association_id, first_day, last_day) "
        "VALUES (%s, %s, '2025-03-01', '2025-03-31') RETURNING id",
        scope,
    )
    return insert_balance(
        OWNER_COMPANY, association_id, period_id, account_id, (5, 7, 2, 10), "owner"
    )


@pytest.mark.django_db(databases=["default", "owner"])
def test_stored_balances_cannot_be_changed_by_the_owner_role() -> None:
    """The owner role, which holds every privilege, is refused an `UPDATE`
    and a `DELETE` on `period_balance` by its trigger."""
    balance_id = _owner_balance()
    assert _current_user("owner") == "homeagent_owner"
    stored = _balances("owner")
    assert len(stored) == 1
    for sql in (
        "UPDATE period_balance SET closing_cents = 11, debit_cents = 8 WHERE id = %s",
        "UPDATE period_balance SET created_at = now() WHERE id = %s",
        "DELETE FROM period_balance WHERE id = %s",
    ):
        with (
            pytest.raises(ProgrammingError, match="period_balance is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, [balance_id], using="owner")
    # The statements did find a row: with nothing to touch they pass,
    # because a row-level trigger fires once per row.
    assert run_sql("DELETE FROM period_balance WHERE id = %s", [uuid4()], "owner") == []
    assert _balances("owner") == stored


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_truncate_the_stored_balances() -> None:
    """The owner role is refused a `TRUNCATE` of `period_balance` by its
    trigger, alone and together with the tables it references."""
    # No fixture and no insert in this test: a TRUNCATE waits for any other
    # transaction that has touched the table, and in the same transaction as
    # an insert it fails earlier, on pending trigger events.
    assert _current_user("owner") == "homeagent_owner"
    for sql in (
        "TRUNCATE period_balance",
        "TRUNCATE period_balance CASCADE",
        # With the journal's lines and, since M1 child 7, the matches that
        # reference them.
        "TRUNCATE period_balance, journal_line, bank_match",
    ):
        with (
            pytest.raises(ProgrammingError, match="period_balance is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")
    # With the lines and not the matches it is refused before a trigger is
    # asked: a match references a journal line.
    with pytest.raises(DatabaseError), transaction.atomic(using="owner"):
        run_sql("TRUNCATE period_balance, journal_line", using="owner")


@pytest.mark.django_db
def test_period_balance_triggers_and_privileges_exist() -> None:
    """`period_balance` has its two append-only triggers, enabled, and the
    app role holds SELECT and INSERT on it and nothing else."""
    triggers = run_sql(
        "SELECT tgname, tgenabled, p.proname "
        "FROM pg_trigger t JOIN pg_proc p ON p.oid = t.tgfoid "
        "WHERE tgrelid = 'period_balance'::regclass AND NOT tgisinternal "
        "ORDER BY 1"
    )
    assert triggers == [
        ("period_balance_immutable", "O", "ledger_append_only"),
        ("period_balance_no_truncate", "O", "ledger_append_only"),
    ]
    grants = run_sql(
        "SELECT privilege_type FROM information_schema.role_table_grants "
        "WHERE table_name = 'period_balance' AND grantee = 'homeagent_app' "
        "ORDER BY 1"
    )
    assert grants == [("INSERT",), ("SELECT",)]


# --- The fence ----------------------------------------------------------------


@pytest.mark.django_db
def test_another_companys_stored_balances_are_invisible_and_unwritable(
    world: World, books: Books, two_companies: TwoCompanies
) -> None:
    """With company A set, no stored balance of company B is visible, none
    can be written under B's company id, and a balance of A cannot name an
    association, a period or an account of B."""
    a, b = world.company, two_companies.b
    set_company(b.id)
    theirs = books_of(b.association_ids[0])
    assert len(_balances()) == 26

    set_company(a.id)
    assert run_sql("SELECT 1 FROM period_balance WHERE company_id = %s", [b.id]) == []
    assert [row[0] for row in run_sql("SELECT company_id FROM period_balance")] == [
        a.id
    ] * 26
    assert not PeriodBalance.objects.filter(company_id=b.id).exists()
    assert PeriodBalance.objects.count() == 26

    march, cash = books.periods["2025-03"].id, books.accounts["operating_cash"].id
    b_march = theirs.periods["2025-03"].id
    b_cash = theirs.accounts["operating_cash"].id
    # Under B's company id, with B's own rows: the fence refuses the insert.
    with (
        pytest.raises(ProgrammingError, match="row-level security"),
        transaction.atomic(),
    ):
        insert_balance(b.id, theirs.association_id, b_march, b_cash)

    # Under A's company id, naming one row of B: the composite references
    # refuse it, though a plain foreign key would not.
    cross: list[tuple[str, tuple[UUID, UUID, UUID]]] = [
        ("period_balance_association_id", (theirs.association_id, march, cash)),
        ("period_balance_period_id", (books.association_id, b_march, cash)),
        ("period_balance_account_id", (books.association_id, march, b_cash)),
    ]
    for prefix, (association_id, period_id, account_id) in cross:
        with pytest.raises(IntegrityError) as error, transaction.atomic():
            insert_balance(a.id, association_id, period_id, account_id)
        assert _constraint(error.value) in {
            f"{prefix}_same_company",
            f"{prefix}_same_association",
            # The association of a row decides which of its other references
            # fail first.
            "period_balance_period_id_same_association",
            "period_balance_account_id_same_association",
        }, prefix
    # With A's own rows the same insert is accepted, so each refusal above
    # was the row of B and nothing else.
    insert_balance(a.id, books.association_id, march, cash)
    assert PeriodBalance.objects.count() == 27

    set_company(b.id)
    assert len(_balances()) == 26


# --- Columns and references ----------------------------------------------------


@pytest.mark.django_db
def test_a_stored_balance_is_well_formed_and_stays_in_one_association(
    world: World, books: Books
) -> None:
    """A balance is refused when its closing figure is not its opening plus
    its debits less its credits, when a debit or credit total is negative,
    when its period or its account belongs to another association, and when
    its period already holds a balance for its account."""
    company_id, association_id = world.company.id, books.association_id
    march, cash = books.periods["2025-03"].id, books.accounts["operating_cash"].id
    # The company's second association, whose ledger the fixture set up.
    other = books_of(world.company.association_ids[1])
    other_march = other.periods["2025-03"].id
    other_cash = other.accounts["operating_cash"].id

    def refused(constraint: str, *row: Any) -> None:
        with pytest.raises(IntegrityError) as error, transaction.atomic():
            insert_balance(*row)
        assert _constraint(error.value) == constraint, row

    scope = (company_id, association_id)
    refused("period_balance_closing_cents_check", *scope, march, cash, (5, 7, 2, 11))
    refused("period_balance_closing_cents_check", *scope, march, cash, (0, 0, 0, 1))
    refused("period_balance_debit_credit_check", *scope, march, cash, (0, -1, 0, -1))
    refused("period_balance_debit_credit_check", *scope, march, cash, (0, 0, -1, 1))
    refused("period_balance_period_id_same_association", *scope, other_march, cash)
    refused("period_balance_account_id_same_association", *scope, march, other_cash)

    # A negative opening and closing are a credit balance, and are accepted.
    insert_balance(*scope, march, cash, (-5, 7, 2, 0))
    refused("period_balance_period_account_uniq", *scope, march, cash)
    # The same account in another month, and another account in this one.
    insert_balance(*scope, books.periods["2025-04"].id, cash)
    insert_balance(*scope, march, books.accounts["reserve_cash"].id)
    assert PeriodBalance.objects.filter(association_id=association_id).count() == 3
