"""The five bank tables in the database itself (L7-14): they are append-only
for every role, they are fenced, a cash account has one bank account, an
account one statement for a month and a journal line one match, and their
columns and references keep a row well formed and inside one association.
Checked with rows written by raw SQL, around the commands.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import IntegrityError, NotSupportedError, ProgrammingError, transaction
from django.db.models import ProtectedError

from actions.tests.world import World
from conftest import TwoCompanies
from ledger.models import (
    BANK_LINE_DIRECTIONS,
    BANK_LINE_KINDS,
    ENTRY_KINDS,
    Account,
    BankAccount,
    BankLine,
    BankMatch,
    BankReconciliation,
    BankStatement,
    JournalLine,
    Period,
)
from ledger.tests.banking import (
    BANK_TABLES,
    cash_line,
    insert_bank_account,
    insert_bank_line,
    insert_match,
    insert_reconciliation,
    insert_statement,
    transfer,
)
from ledger.tests.books import (
    Books,
    books_of,
    check_constraints_now,
    insert_entry,
    insert_line,
    new_books,
    run_sql,
)
from ledger.tests.documents import bill, pay
from ledger.tests.test_document_tables import OWNER_COMPANY, _owner_documents
from tenancy.context import set_company

MODELS = (BankAccount, BankStatement, BankLine, BankMatch, BankReconciliation)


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
        for table in BANK_TABLES
    }


def _refused(constraint: str, insert: Any, *arguments: Any, **columns: Any) -> None:
    """The insert is refused by the constraint with that name, and leaves
    the transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert(*arguments, **columns)
    assert _constraint(error.value) == constraint, (constraint, arguments, columns)


@pytest.fixture
def bank_books(world: World) -> tuple[Books, UUID, UUID, UUID]:
    """New books with 1,000 of operating cash and 2,000 of reserve cash, a
    unit that paid 100 on January 10, and one transfer of 50. Returns the
    books and the ids of three journal lines: the payment's cash line, and
    the transfer's lines on operating cash and on reserve cash."""
    books = new_books(world.admin, operating=1_000, reserve=2_000)
    unit_id = world.fresh_unit(books.association_id)
    bill(world.admin, unit_id, "2025-01", "2025-01-01", 200, 50)
    received = pay(world.admin, unit_id, "2025-01-10", 100)
    moved = transfer(world.admin, books, "2025-01-12", 50)
    return (
        books,
        cash_line(received["entry_id"]),
        cash_line(moved),
        cash_line(moved, "reserve_cash"),
    )


# --- Append-only --------------------------------------------------------------


@pytest.mark.django_db
def test_bank_rows_cannot_be_changed_by_the_app_role(books: Books) -> None:
    """The app role cannot `UPDATE`, `DELETE` or `TRUNCATE` a row of any of
    the five bank tables, by raw SQL or through the ORM."""
    assert _current_user() == "homeagent_app"
    stored = _rows()
    # The fixture's second association holds one row in each.
    assert all(len(rows) == 1 for rows in stored.values())
    attempts = [
        "UPDATE bank_account SET name = 'Renamed'",
        "UPDATE bank_account SET opening_balance_cents = 1",
        "DELETE FROM bank_account",
        "TRUNCATE bank_account CASCADE",
        "UPDATE bank_statement SET closing_balance_cents = 1",
        "UPDATE bank_statement SET line_count = 2",
        "DELETE FROM bank_statement",
        "TRUNCATE bank_statement CASCADE",
        "UPDATE bank_line SET amount_cents = 1",
        "UPDATE bank_line SET posted_date = '2025-01-01'",
        "DELETE FROM bank_line",
        "TRUNCATE bank_line CASCADE",
        "UPDATE bank_match SET created_at = now()",
        "DELETE FROM bank_match",
        "TRUNCATE bank_match",
        "UPDATE bank_reconciliation SET ledger_balance_cents = 1",
        "DELETE FROM bank_reconciliation",
        "TRUNCATE bank_reconciliation",
        f"TRUNCATE {', '.join(BANK_TABLES)}",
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
    # Nothing references a match, so the ORM gets as far as the database.
    # A reconciliation is no longer among such tables: a review references
    # it (docs/specs/r1-who-checked-and-what-was-sent.md).
    for model in (BankMatch,):
        with pytest.raises(ProgrammingError), transaction.atomic():
            model._default_manager.all().delete()
    # The fixture's review references the fixture's reconciliation, so the
    # ORM refuses the delete before the database is asked.
    with pytest.raises(ProtectedError), transaction.atomic():
        BankReconciliation._default_manager.all().delete()
    assert _rows() == stored


def _owner_bank_rows() -> dict[str, UUID]:
    """A company with one row in each of the five bank tables, written
    through the owner alias: a bank account behind operating cash, a March
    statement of one deposit, its match to the cash line of the company's
    one owner payment, and a reconciliation. Returns the id of the row in
    each table."""
    payment_id = _owner_documents()["owner_payment"]
    ((association_id, entry_id),) = run_sql(
        "SELECT association_id, entry_id FROM owner_payment WHERE id = %s",
        [payment_id],
        "owner",
    )
    ((cash_id,),) = run_sql(
        "SELECT id FROM ledger_account WHERE association_id = %s "
        "AND role = 'operating_cash'",
        [association_id],
        "owner",
    )
    ((period_id,),) = run_sql(
        "SELECT id FROM ledger_period WHERE association_id = %s",
        [association_id],
        "owner",
    )
    ((journal_line_id,),) = run_sql(
        "SELECT id FROM journal_line WHERE entry_id = %s AND account_id = %s",
        [entry_id, cash_id],
        "owner",
    )
    # The same shape the raw-SQL helpers take for the default connection.
    books = Books(
        OWNER_COMPANY,
        association_id,
        {"operating_cash": Account(id=cash_id)},
        {"2025-03": Period(id=period_id)},
    )
    account = insert_bank_account(books, "operating_cash", 0, using="owner")
    statement = insert_statement(books, account, "2025-03", 0, 100, 1, using="owner")
    line = insert_bank_line(
        books, statement, 1, "2025-03-11", "deposit", 100, using="owner"
    )
    match = insert_match(books, line, journal_line_id, using="owner")
    reconciliation = insert_reconciliation(
        books, statement, (100, 100, 0, 0), using="owner"
    )
    check_constraints_now(using="owner")
    return {
        "bank_account": account,
        "bank_statement": statement,
        "bank_line": line,
        "bank_match": match,
        "bank_reconciliation": reconciliation,
    }


@pytest.mark.django_db(databases=["default", "owner"])
def test_bank_rows_cannot_be_changed_by_the_owner_role() -> None:
    """The owner role, which holds every privilege, is refused an `UPDATE`
    and a `DELETE` on each of the five bank tables by their triggers."""
    row_ids = _owner_bank_rows()
    assert _current_user("owner") == "homeagent_owner"
    assert set(row_ids) == set(BANK_TABLES)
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
        "UPDATE bank_account SET opening_balance_cents = 100",
        "UPDATE bank_statement SET closing_balance_cents = 0",
        "UPDATE bank_line SET amount_cents = 1",
        "UPDATE bank_match SET bank_line_id = bank_line_id",
        "UPDATE bank_reconciliation SET ledger_balance_cents = 1",
    ):
        with (
            pytest.raises(ProgrammingError, match="is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")
    assert _rows("owner") == stored


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_truncate_the_bank_tables() -> None:
    """The owner role is refused a `TRUNCATE` of each of the five tables by
    their triggers."""
    # No fixture and no insert in this test, for the reason given in
    # test_owner_role_cannot_truncate_the_journal.
    assert _current_user("owner") == "homeagent_owner"
    for sql in (
        "TRUNCATE bank_match",
        "TRUNCATE bank_reconciliation, reconciliation_review",
        "TRUNCATE bank_line, bank_match",
        (
            "TRUNCATE bank_statement, bank_line, bank_match, bank_reconciliation, "
            "reconciliation_review"
        ),
        f"TRUNCATE {', '.join(BANK_TABLES)}, reconciliation_review",
        "TRUNCATE bank_account CASCADE",
        "TRUNCATE bank_statement CASCADE",
        "TRUNCATE bank_line CASCADE",
        "TRUNCATE journal_line CASCADE",
    ):
        with (
            pytest.raises(ProgrammingError, match="is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")
    # A reconciliation is referenced by its review, so PostgreSQL refuses
    # to truncate the reconciliations alone before it asks any trigger.
    with (
        pytest.raises(NotSupportedError, match="foreign key"),
        transaction.atomic(using="owner"),
    ):
        run_sql("TRUNCATE bank_reconciliation", using="owner")


@pytest.mark.django_db
def test_bank_triggers_and_privileges_exist() -> None:
    """Each of the five tables has its two append-only triggers, enabled,
    and the app role holds SELECT and INSERT on it and nothing else."""
    triggers = run_sql(
        "SELECT tgrelid::regclass::text, tgname, tgenabled, p.proname "
        "FROM pg_trigger t JOIN pg_proc p ON p.oid = t.tgfoid "
        "WHERE tgrelid::regclass::text = ANY(%s) AND NOT tgisinternal "
        "ORDER BY 1, 2",
        [list(BANK_TABLES)],
    )
    assert triggers == [
        (table, f"{table}_{suffix}", "O", "ledger_append_only")
        for table in sorted(BANK_TABLES)
        for suffix in ("immutable", "no_truncate")
    ]
    grants: dict[str, list[str]] = {table: [] for table in BANK_TABLES}
    for table, privilege in run_sql(
        "SELECT table_name, privilege_type FROM information_schema.role_table_grants "
        "WHERE table_name = ANY(%s) AND grantee = 'homeagent_app' ORDER BY 1, 2",
        [list(BANK_TABLES)],
    ):
        grants[table].append(privilege)
    assert grants == {table: ["INSERT", "SELECT"] for table in BANK_TABLES}


# --- The fence ----------------------------------------------------------------


@pytest.mark.django_db
def test_another_companys_bank_rows_are_invisible_and_unwritable(
    world: World, two_companies: TwoCompanies
) -> None:
    """With company A set, no bank row of company B is visible, none can be
    written under B's company id, and a row of A cannot name a cash account,
    a bank account, a period, a statement, a bank line or a journal line of
    B."""
    a, b = world.company, two_companies.b
    set_company(b.id)
    theirs = books_of(b.association_ids[1])
    assert all(len(rows) == 1 for rows in _rows().values())

    set_company(a.id)
    mine = books_of(a.association_ids[1])
    for table in BANK_TABLES:
        assert run_sql(f"SELECT 1 FROM {table} WHERE company_id = %s", [b.id]) == []
        seen = [row[0] for row in run_sql(f"SELECT company_id FROM {table}")]
        assert seen == [a.id], table
    for model in MODELS:
        assert not model._default_manager.filter(company_id=b.id).exists()
    assert not BankAccount.objects.filter(pk=b.bank_account_id).exists()

    # Under B's company id, with B's own rows: the fence refuses the insert.
    with (
        pytest.raises(ProgrammingError, match="row-level security"),
        transaction.atomic(),
    ):
        insert_bank_account(theirs, "operating_cash", 0)

    # Under A's company id, naming one row of B: the composite references
    # refuse it, though a plain foreign key would not.
    _refused(
        "bank_account_cash_account_id_same_company",
        insert_bank_account,
        mine,
        "operating_cash",
        0,
        cash_account_id=theirs.accounts["operating_cash"].id,
    )
    _refused(
        "bank_statement_bank_account_id_same_company",
        insert_statement,
        mine,
        b.bank_account_id,
        "2025-02",
        300,
        300,
    )
    _refused(
        "bank_statement_period_id_same_company",
        insert_statement,
        mine,
        a.bank_account_id,
        "2025-02",
        300,
        300,
        period_id=theirs.periods["2025-02"].id,
    )
    _refused(
        "bank_line_statement_id_same_company",
        insert_bank_line,
        mine,
        b.bank_statement_id,
        2,
        "2025-01-31",
        "interest",
        1,
    )
    # A journal line of A that has no match: the other line of the entry
    # that recorded A's interest. Since M1 child 9 the association also
    # holds the two lines of the entry that closes its fiscal year, so the
    # line is asked for by its entry's kind as well.
    unmatched = JournalLine.objects.exclude(pk=a.bank_journal_line_id).get(
        association_id=a.association_ids[1], entry__kind="bank_item"
    )
    _refused(
        "bank_match_bank_line_id_same_company",
        insert_match,
        mine,
        b.bank_line_id,
        unmatched.id,
    )
    _refused(
        "bank_reconciliation_statement_id_same_company",
        insert_reconciliation,
        mine,
        b.bank_statement_id,
        (300, 300, 0, 0),
    )
    # A new line of A's own statement, matched to a journal line of B.
    line = insert_bank_line(mine, a.bank_statement_id, 2, "2025-01-31", "interest", 1)
    _refused(
        "bank_match_journal_line_id_same_company",
        insert_match,
        mine,
        line,
        b.bank_journal_line_id,
    )

    set_company(b.id)
    assert all(len(rows) == 1 for rows in _rows().values())


# --- One bank account, one statement, one match --------------------------------


@pytest.mark.django_db
def test_the_database_refuses_a_second_account_statement_and_match(
    bank_books: tuple[Books, UUID, UUID, UUID],
) -> None:
    """The database refuses a second bank account on one cash account, a
    second statement for one account and month, a second line under one
    number, and a second match of one journal line, to the same bank line
    or to another. The second row differs from the first in every column
    the key does not hold, so the key is those columns and no more."""
    books, received, _, _ = bank_books
    account = insert_bank_account(books, "operating_cash", 1_000)
    _refused(
        "bank_account_cash_account_uniq",
        insert_bank_account,
        books,
        "operating_cash",
        0,
        name="A second account, under another name",
        opened_on="2025-02-01",
    )
    # The other cash account takes one of its own.
    reserve = insert_bank_account(books, "reserve_cash", 2_000)

    statement = insert_statement(books, account, "2025-01", 1_000, 1_100, 1)
    _refused(
        "bank_statement_bank_account_period_uniq",
        insert_statement,
        books,
        account,
        "2025-01",
        1_000,
        1_000,
    )
    # Another month, and the other account, are each accepted.
    insert_statement(books, account, "2025-02", 1_100, 1_100)
    insert_statement(books, reserve, "2025-01", 2_000, 2_000)

    first = insert_bank_line(books, statement, 1, "2025-01-11", "deposit", 100)
    _refused(
        "bank_line_statement_line_no_uniq",
        insert_bank_line,
        books,
        statement,
        1,
        "2025-01-12",
        "check",
        5,
        "1001",
    )
    second = insert_bank_line(books, statement, 2, "2025-01-12", "deposit", 5)

    insert_match(books, first, received)
    for bank_line_id in (first, second):
        _refused(
            "bank_match_journal_line_uniq", insert_match, books, bank_line_id, received
        )
    assert BankMatch.objects.filter(journal_line_id=received).count() == 1
    # A statement may be reconciled more than once.
    insert_reconciliation(books, statement, (1_100, 1_100, 0, 0))
    insert_reconciliation(books, statement, (1_100, 1_100, 0, 0))
    assert BankReconciliation.objects.filter(statement_id=statement).count() == 2


# --- Columns and references ---------------------------------------------------


@pytest.mark.django_db
def test_bank_rows_stay_inside_one_association(
    world: World, bank_books: tuple[Books, UUID, UUID, UUID]
) -> None:
    """A bank account cannot stand behind another association's cash
    account, a statement cannot name another association's bank account or
    period, and a line, a match and a reconciliation cannot name another
    association's statement, bank line or journal line: the references that
    include the association refuse each."""
    books, received, _, _ = bank_books
    other = new_books(world.admin, operating=500)
    account = insert_bank_account(books, "operating_cash", 1_000)
    statement = insert_statement(books, account, "2025-01", 1_000, 1_100, 1)
    line = insert_bank_line(books, statement, 1, "2025-01-11", "deposit", 100)

    _refused(
        "bank_account_cash_account_id_same_association",
        insert_bank_account,
        other,
        "operating_cash",
        500,
        cash_account_id=books.accounts["reserve_cash"].id,
    )
    _refused(
        "bank_statement_bank_account_id_same_association",
        insert_statement,
        other,
        account,
        "2025-01",
        1_000,
        1_000,
    )
    _refused(
        "bank_statement_period_id_same_association",
        insert_statement,
        books,
        account,
        "2025-02",
        1_100,
        1_100,
        period_id=other.periods["2025-02"].id,
    )
    _refused(
        "bank_line_statement_id_same_association",
        insert_bank_line,
        other,
        statement,
        2,
        "2025-01-12",
        "deposit",
        1,
    )
    _refused(
        "bank_match_bank_line_id_same_association",
        insert_match,
        other,
        line,
        received,
    )
    other_account = insert_bank_account(other, "operating_cash", 500)
    other_statement = insert_statement(other, other_account, "2025-01", 500, 600, 1)
    other_line = insert_bank_line(
        other, other_statement, 1, "2025-01-11", "deposit", 100
    )
    _refused(
        "bank_match_journal_line_id_same_association",
        insert_match,
        other,
        other_line,
        received,
    )
    _refused(
        "bank_reconciliation_statement_id_same_association",
        insert_reconciliation,
        other,
        statement,
        (1_100, 1_100, 0, 0),
    )
    # Inside one association each is accepted.
    insert_match(books, line, received)
    insert_reconciliation(books, statement, (1_100, 1_100, 0, 0))


@pytest.mark.django_db
def test_bank_columns_refuse_what_their_rules_forbid(
    bank_books: tuple[Books, UUID, UUID, UUID],
) -> None:
    """Each column rule of the five tables is a constraint: a name of 1 to
    100 characters, balances and a line count of zero or more, a line
    number from 1, a kind and a direction of the lists, an amount above
    zero, a reference of 1 to 100 characters and a description of 1 to 200,
    and an actor whose id is null exactly when it is the system."""
    books, _, _, _ = bank_books
    _refused(
        "bank_account_opening_balance_cents_check",
        insert_bank_account,
        books,
        "operating_cash",
        -1,
    )
    for name in ("", "n" * 101):
        _refused(
            "bank_account_name_check",
            insert_bank_account,
            books,
            "operating_cash",
            0,
            name=name,
        )
    account = insert_bank_account(books, "operating_cash", 0, name="n" * 100)

    for opening, closing in ((-1, 0), (0, -1)):
        _refused(
            "bank_statement_balances_check",
            insert_statement,
            books,
            account,
            "2025-01",
            opening,
            closing,
        )
    _refused(
        "bank_statement_line_count_check",
        insert_statement,
        books,
        account,
        "2025-01",
        0,
        0,
        -1,
    )
    statement = insert_statement(books, account, "2025-01", 0, 0)

    def line(
        constraint: str, line_no: int = 1, cents: int = 100, **columns: Any
    ) -> None:
        _refused(
            constraint,
            insert_bank_line,
            books,
            statement,
            line_no,
            "2025-01-15",
            columns.pop("kind", "deposit"),
            cents,
            **columns,
        )

    line("bank_line_line_no_check", line_no=0)
    line("bank_line_kind_check", kind="wire")
    line("bank_line_direction_check", direction="sideways")
    for cents in (0, -100):
        line("bank_line_amount_cents_check", cents=cents)
    for reference in ("", "r" * 101):
        line("bank_line_reference_check", reference=reference)
    for description in ("", "d" * 201):
        line("bank_line_description_check", description=description)
    # Every kind and direction of the lists is accepted, at full length. The
    # database does not ask that a line goes the way of its kind, is dated
    # in its statement's month or adds up: commands and the bank check do.
    for line_no, kind in enumerate(BANK_LINE_KINDS, start=1):
        for offset, direction in enumerate(BANK_LINE_DIRECTIONS):
            insert_bank_line(
                books,
                statement,
                2 * line_no + offset,
                "2026-06-15",
                kind,
                1,
                "r" * 100,
                direction=direction,
                description="d" * 200,
            )
    assert BankLine.objects.filter(statement_id=statement).count() == 12

    _refused(
        "bank_reconciliation_reconciled_by_type_check",
        insert_reconciliation,
        books,
        statement,
        (0, 0, 0, 0),
        reconciled_by_type="robot",
        reconciled_by_id=uuid4(),
    )
    for by_type, by_id in (("system", uuid4()), ("staff", None), ("agent", None)):
        _refused(
            "bank_reconciliation_reconciled_by_id_check",
            insert_reconciliation,
            books,
            statement,
            (0, 0, 0, 0),
            reconciled_by_type=by_type,
            reconciled_by_id=by_id,
        )
    # Figures that do not agree, and a balance below zero, are accepted: the
    # bank check is what reports them.
    insert_reconciliation(
        books,
        statement,
        (90, -100, 0, 0),
        reconciled_by_type="staff",
        reconciled_by_id=uuid4(),
    )


@pytest.mark.django_db
def test_the_journal_takes_the_two_new_kinds_of_entry(books: Books) -> None:
    """`journal_entry_kind_check` allows `interfund_transfer` and
    `bank_item` beside the eight kinds before them, and no other; and
    `journal_line` has the key that includes the association."""
    assert ENTRY_KINDS[-3:] == ["interfund_transfer", "bank_item", "year_end"]
    assert len(ENTRY_KINDS) == 11
    for kind in ("interfund_transfer", "bank_item"):
        entry_id = insert_entry(books, "2025-03-10", 2, kind=kind)
        insert_line(books, entry_id, 1, "expense_bank_fees", 10)
        insert_line(books, entry_id, 2, "operating_cash", -10)
    check_constraints_now()
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert_entry(books, "2025-03-10", 2, kind="bank_transfer")
    assert _constraint(error.value) == "journal_entry_kind_check"
    assert run_sql(
        "SELECT conname FROM pg_constraint WHERE conrelid = 'journal_line'::regclass "
        "AND conname = 'journal_line_company_association_id_uniq' AND contype = 'u'"
    ) == [("journal_line_company_association_id_uniq",)]
