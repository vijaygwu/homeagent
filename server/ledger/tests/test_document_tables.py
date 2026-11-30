"""The four document tables in the database itself (L3-15): they are
append-only for every role, they are fenced, and their columns and
references keep a document well formed and inside one association. Checked
with rows written by raw SQL, around the commands.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import DatabaseError, IntegrityError, ProgrammingError, transaction

from actions.tests.world import World
from conftest import TwoCompanies
from ledger.models import (
    Account,
    OwnerApplication,
    OwnerCharge,
    OwnerPayment,
    Period,
    VendorBill,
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
from ledger.tests.documents import (
    DOCUMENT_TABLES,
    insert_application,
    insert_bill,
    insert_charge,
    insert_payment,
    raw_bill,
    raw_charge,
    raw_payment,
)
from tenancy.context import set_company

# Rows the owner-role test makes for itself: the owner alias cannot see what
# the default connection has not committed.
OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000d3")


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def _column(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "column_name", None)
    return None if name is None else str(name)


def _current_user(using: str = "default") -> str:
    ((user,),) = run_sql("SELECT current_user", using=using)
    return str(user)


def _document_rows() -> dict[str, list[tuple[Any, ...]]]:
    return {
        table: run_sql(f"SELECT * FROM {table} ORDER BY id")
        for table in DOCUMENT_TABLES
    }


# --- Append-only --------------------------------------------------------------


@pytest.mark.django_db
def test_documents_cannot_be_changed_by_the_app_role(books: Books) -> None:
    """The app role cannot `UPDATE`, `DELETE` or `TRUNCATE` a charge, a
    payment, an application or a bill, by raw SQL or through the ORM."""
    assert _current_user() == "homeagent_app"
    stored = _document_rows()
    assert all(len(rows) == 1 for rows in stored.values())
    attempts = [
        "UPDATE owner_charge SET amount_cents = 1",
        "UPDATE owner_charge SET due_date = '2025-02-01'",
        "DELETE FROM owner_charge",
        "TRUNCATE owner_charge CASCADE",
        "UPDATE owner_payment SET amount_cents = 1",
        "UPDATE owner_payment SET received_date = '2025-02-01'",
        "DELETE FROM owner_payment",
        "TRUNCATE owner_payment CASCADE",
        "UPDATE owner_application SET amount_cents = 1",
        "UPDATE owner_application SET effective_date = '2025-02-01'",
        "DELETE FROM owner_application",
        "TRUNCATE owner_application",
        "UPDATE vendor_bill SET amount_cents = 1",
        "UPDATE vendor_bill SET invoice_number = 'changed'",
        "DELETE FROM vendor_bill",
        "TRUNCATE vendor_bill",
        "TRUNCATE owner_charge, owner_payment, owner_application, vendor_bill",
    ]
    for sql in attempts:
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            run_sql(sql)
    for model in (OwnerCharge, OwnerPayment, OwnerApplication, VendorBill):
        with pytest.raises(ProgrammingError), transaction.atomic():
            model._default_manager.update(amount_cents=1)
    # Nothing references these two, so the ORM gets as far as the database.
    for model in (OwnerApplication, VendorBill):
        with pytest.raises(ProgrammingError), transaction.atomic():
            model._default_manager.all().delete()
    assert _document_rows() == stored


def _owner_documents() -> dict[str, UUID]:
    """A company with one charge, one payment, one application and one bill,
    each behind a balanced entry, written through the owner alias. Returns
    the id of the row in each of the four tables."""
    set_company(OWNER_COMPANY, using="owner")

    def one(sql: str, params: list[Any]) -> UUID:
        ((value,),) = run_sql(sql, params, using="owner")
        assert isinstance(value, UUID)
        return value

    run_sql(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Documents Management')",
        [OWNER_COMPANY],
        using="owner",
    )
    association_id = one(
        "INSERT INTO association (company_id, name, kind, state) "
        "VALUES (%s, 'Owner Documents Association', 'hoa', 'TX') RETURNING id",
        [OWNER_COMPANY],
    )
    scope = [OWNER_COMPANY, association_id]
    unit_id = one(
        "INSERT INTO unit (company_id, association_id, label, street, city, "
        "postal_code) VALUES (%s, %s, '101', '101 Owner Way', 'Springfield', "
        "'00000') RETURNING id",
        scope,
    )
    vendor_id = one(
        "INSERT INTO vendor (company_id, name, trade) "
        "VALUES (%s, 'Owner Plumbing', 'plumbing') RETURNING id",
        [OWNER_COMPANY],
    )
    fund_id = one(
        "INSERT INTO ledger_fund (company_id, association_id, code, name) "
        "VALUES (%s, %s, 'operating', 'Operating fund') RETURNING id",
        scope,
    )
    accounts = {}
    for code, role, kind, subledger in (
        ("1000", "operating_cash", "asset", "none"),
        ("1200", "assessments_receivable", "asset", "owner"),
        ("2000", "operating_payable", "liability", "vendor"),
        ("4000", "operating_assessment_revenue", "revenue", "none"),
        ("6200", "expense_plumbing", "expense", "none"),
    ):
        account_id = one(
            "INSERT INTO ledger_account (company_id, association_id, fund_id, code, "
            "role, name, type, subledger) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
            [*scope, fund_id, code, role, role, kind, subledger],
        )
        accounts[role] = Account(
            id=account_id, role=role, fund_id=fund_id, subledger=subledger
        )
    period_id = one(
        "INSERT INTO ledger_period (company_id, association_id, first_day, last_day) "
        "VALUES (%s, %s, '2025-03-01', '2025-03-31') RETURNING id",
        scope,
    )
    # The same shape the raw-SQL helpers take for the default connection.
    books = Books(
        OWNER_COMPANY, association_id, accounts, {"2025-03": Period(id=period_id)}
    )

    def entry(kind: str, *rows: tuple[str, int, dict[str, UUID]]) -> UUID:
        entry_id = insert_entry(books, "2025-03-10", len(rows), "owner", kind=kind)
        for number, (role, cents, party) in enumerate(rows, start=1):
            insert_line(books, entry_id, number, role, cents, "owner", **party)
        return entry_id

    unit, vendor = {"unit_id": unit_id}, {"vendor_id": vendor_id}
    charge_entry = entry(
        "assessment",
        ("assessments_receivable", 100, unit),
        ("operating_assessment_revenue", -100, {}),
    )
    receipt = entry(
        "owner_payment",
        ("operating_cash", 100, {}),
        ("assessments_receivable", -100, unit),
    )
    invoice_entry = entry(
        "vendor_invoice",
        ("expense_plumbing", 50, {}),
        ("operating_payable", -50, vendor),
    )
    charge_id = insert_charge(
        books, unit_id, charge_entry, "2025-03-10", 100, using="owner"
    )
    payment_id = insert_payment(
        books, unit_id, receipt, "2025-03-10", 100, using="owner"
    )
    application_id = insert_application(
        books, unit_id, charge_id, payment_id, receipt, "2025-03-10", 100, using="owner"
    )
    bill_id = insert_bill(
        books,
        vendor_id,
        invoice_entry,
        "2025-03-10",
        50,
        "expense_plumbing",
        using="owner",
    )
    check_constraints_now(using="owner")
    return {
        "owner_charge": charge_id,
        "owner_payment": payment_id,
        "owner_application": application_id,
        "vendor_bill": bill_id,
    }


@pytest.mark.django_db(databases=["default", "owner"])
def test_documents_cannot_be_changed_by_the_owner_role() -> None:
    """The owner role, which holds every privilege, is refused an `UPDATE`
    and a `DELETE` on each of the four tables by their triggers."""
    row_ids = _owner_documents()
    assert _current_user("owner") == "homeagent_owner"
    assert set(row_ids) == set(DOCUMENT_TABLES)
    stored = {
        table: run_sql(f"SELECT * FROM {table}", using="owner")
        for table in DOCUMENT_TABLES
    }
    assert all(len(rows) == 1 for rows in stored.values())
    for table, row_id in row_ids.items():
        for sql in (
            f"UPDATE {table} SET amount_cents = 1 WHERE id = %s",
            f"UPDATE {table} SET created_at = now() WHERE id = %s",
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
    assert stored == {
        table: run_sql(f"SELECT * FROM {table}", using="owner")
        for table in DOCUMENT_TABLES
    }


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_truncate_the_documents() -> None:
    """The owner role is refused a `TRUNCATE` of each of the four tables by
    their triggers."""
    # No fixture and no insert in this test, for the reason given in
    # test_owner_role_cannot_truncate_the_journal.
    assert _current_user("owner") == "homeagent_owner"
    for sql in (
        "TRUNCATE owner_application",
        # A bill together with the two tables of child 6, which reference
        # it, and with what a person did with an email of the invoice
        # inbox, `email_handling`, which names the bill that was recorded
        # by hand (docs/specs/i2-a-next-step-in-the-inbox.md), and with the
        # due days a person gave a bill, `vendor_bill_due_day`, which
        # reference the bill too (docs/specs/w1-when-it-is-due.md).
        (
            "TRUNCATE vendor_bill, vendor_bill_approval, vendor_payment, "
            "email_handling, vendor_bill_due_day"
        ),
        "TRUNCATE owner_charge, owner_application",
        "TRUNCATE owner_payment, owner_application",
        # The same, with the three other document tables: the inbox's
        # handling and a bill's due days reference the bill here too.
        (
            "TRUNCATE owner_charge, owner_payment, owner_application, vendor_bill, "
            "vendor_bill_approval, vendor_payment, email_handling, "
            "vendor_bill_due_day"
        ),
        "TRUNCATE owner_charge CASCADE",
        "TRUNCATE owner_payment CASCADE",
    ):
        with (
            pytest.raises(ProgrammingError, match="is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")
    # On their own, a charge and a payment are refused before their trigger
    # is asked: owner_application references them.
    for table in ("owner_charge", "owner_payment"):
        with pytest.raises(DatabaseError), transaction.atomic(using="owner"):
            run_sql(f"TRUNCATE {table}", using="owner")
    # So is a bill, on its own and with the other three document tables,
    # since child 6: its approval and its payment reference it.
    for sql in (
        "TRUNCATE vendor_bill",
        "TRUNCATE owner_charge, owner_payment, owner_application, vendor_bill",
    ):
        with pytest.raises(DatabaseError), transaction.atomic(using="owner"):
            run_sql(sql, using="owner")


@pytest.mark.django_db
def test_document_triggers_and_privileges_exist() -> None:
    """Each of the four tables has its two append-only triggers, enabled,
    and the app role holds SELECT and INSERT on it and nothing else."""
    triggers = run_sql(
        "SELECT tgrelid::regclass::text, tgname, tgenabled, p.proname "
        "FROM pg_trigger t JOIN pg_proc p ON p.oid = t.tgfoid "
        "WHERE tgrelid::regclass::text = ANY(%s) AND NOT tgisinternal "
        "ORDER BY 1, 2",
        [list(DOCUMENT_TABLES)],
    )
    assert triggers == [
        (table, f"{table}_{suffix}", "O", "ledger_append_only")
        for table in sorted(DOCUMENT_TABLES)
        for suffix in ("immutable", "no_truncate")
    ]
    grants: dict[str, list[str]] = {table: [] for table in DOCUMENT_TABLES}
    for table, privilege in run_sql(
        "SELECT table_name, privilege_type FROM information_schema.role_table_grants "
        "WHERE table_name = ANY(%s) AND grantee = 'homeagent_app' ORDER BY 1, 2",
        [list(DOCUMENT_TABLES)],
    ):
        grants[table].append(privilege)
    assert grants == {table: ["INSERT", "SELECT"] for table in DOCUMENT_TABLES}


# --- The fence ----------------------------------------------------------------


@pytest.mark.django_db
def test_another_companys_documents_are_invisible_and_unwritable(
    world: World, books: Books, two_companies: TwoCompanies
) -> None:
    """With company A set, no document of company B is visible, none can be
    written under B's company id, and a document of A cannot name a unit, an
    entry, a vendor or an account of B."""
    a, b = world.company, two_companies.b
    set_company(b.id)
    theirs = books_of(b.association_ids[0])
    b_rows = _document_rows()
    assert all(len(rows) == 1 for rows in b_rows.values())
    b_charge = OwnerCharge.objects.get()
    b_payment = OwnerPayment.objects.get()
    b_bill = VendorBill.objects.get()

    set_company(a.id)
    for table in DOCUMENT_TABLES:
        assert run_sql(f"SELECT 1 FROM {table} WHERE company_id = %s", [b.id]) == []
        seen = [row[0] for row in run_sql(f"SELECT company_id FROM {table}")]
        assert seen == [a.id], table
    for model in (OwnerCharge, OwnerPayment, OwnerApplication, VendorBill):
        assert not model._default_manager.filter(company_id=b.id).exists()
    assert not OwnerCharge.objects.filter(pk=b_charge.id).exists()

    a_unit, a_vendor = a.unit_ids[0], a.vendor_id
    a_charge = OwnerCharge.objects.get()
    a_payment = OwnerPayment.objects.get()

    # Under B's company id, with B's own rows: the fence refuses the insert.
    planted: list[tuple[Any, ...]] = [
        (insert_charge, theirs, b.unit_ids[0], b_charge.entry_id, "2025-03-01", 100),
        (insert_payment, theirs, b.unit_ids[0], b_payment.entry_id, "2025-03-01", 100),
        (
            insert_application,
            theirs,
            b.unit_ids[0],
            b_charge.id,
            b_payment.id,
            b_payment.entry_id,
            "2025-03-01",
            1,
        ),
        (insert_bill, theirs, b.vendor_id, b_bill.entry_id, "2025-03-01", 100),
    ]
    for insert, *row in planted:
        with (
            pytest.raises(ProgrammingError, match="row-level security"),
            transaction.atomic(),
        ):
            insert(*row)

    # Under A's company id, naming one row of B: the composite references
    # refuse it, though a plain foreign key would not.
    cross: list[tuple[set[str], Any, tuple[Any, ...], dict[str, Any]]] = [
        (
            {
                "owner_charge_unit_id_same_company",
                "owner_charge_unit_id_same_association",
            },
            insert_charge,
            (books, b.unit_ids[0], a_charge.entry_id, "2025-03-01", 100),
            {},
        ),
        (
            {
                "owner_charge_entry_id_same_company",
                "owner_charge_entry_id_same_association",
            },
            insert_charge,
            (books, a_unit, b_charge.entry_id, "2025-03-01", 100),
            {},
        ),
        (
            {
                "owner_payment_unit_id_same_company",
                "owner_payment_unit_id_same_association",
            },
            insert_payment,
            (books, b.unit_ids[0], a_payment.entry_id, "2025-03-01", 100),
            {},
        ),
        (
            {
                "owner_payment_entry_id_same_company",
                "owner_payment_entry_id_same_association",
            },
            insert_payment,
            (books, a_unit, b_payment.entry_id, "2025-03-01", 100),
            {},
        ),
        (
            {
                "owner_application_charge_id_same_company",
                "owner_application_charge_id_same_unit",
            },
            insert_application,
            (
                books,
                a_unit,
                b_charge.id,
                a_payment.id,
                a_payment.entry_id,
                "2025-03-01",
                1,
            ),
            {},
        ),
        (
            {
                "owner_application_payment_id_same_company",
                "owner_application_payment_id_same_unit",
            },
            insert_application,
            (
                books,
                a_unit,
                a_charge.id,
                b_payment.id,
                a_payment.entry_id,
                "2025-03-01",
                1,
            ),
            {},
        ),
        (
            {
                "owner_application_entry_id_same_company",
                "owner_application_entry_id_same_association",
            },
            insert_application,
            (
                books,
                a_unit,
                a_charge.id,
                a_payment.id,
                b_payment.entry_id,
                "2025-03-01",
                1,
            ),
            {},
        ),
        (
            {"vendor_bill_vendor_id_same_company"},
            insert_bill,
            (books, b.vendor_id, a_charge.entry_id, "2025-03-01", 100),
            {},
        ),
        (
            {
                "vendor_bill_expense_account_id_same_company",
                "vendor_bill_expense_account_id_same_association",
            },
            insert_bill,
            (books, a_vendor, a_charge.entry_id, "2025-03-01", 100),
            {"expense_account_id": theirs.accounts["expense_landscaping"].id},
        ),
        (
            {
                "vendor_bill_entry_id_same_company",
                "vendor_bill_entry_id_same_association",
            },
            insert_bill,
            (books, a_vendor, b_bill.entry_id, "2025-03-01", 100),
            {},
        ),
        (
            {
                "owner_charge_association_id_same_company",
                "owner_charge_unit_id_same_association",
                "owner_charge_entry_id_same_association",
            },
            insert_charge,
            (books, a_unit, a_charge.entry_id, "2025-03-01", 100),
            {"association_id": b.association_ids[0]},
        ),
    ]
    for constraints, insert, arguments, columns in cross:
        with pytest.raises(IntegrityError) as error, transaction.atomic():
            insert(*arguments, **columns)
        assert _constraint(error.value) in constraints, constraints

    set_company(b.id)
    assert _document_rows() == b_rows


# --- Columns and references ---------------------------------------------------


@pytest.mark.django_db
def test_document_columns_follow_their_rules(world: World) -> None:
    """Each column rule of the four tables is a constraint: the kind, the
    form of the period label, amounts above zero, a reserve share from 0 to
    the amount, the payment method, the lengths of the reference, the
    invoice number and the description, and the two unique keys. A value at
    each bound is accepted."""
    books = new_books(world.admin)
    unit_id = world.fresh_unit(books.association_id)
    vendor_id = world.company.vendor_id
    charge_id, charge_entry = raw_charge(
        books, unit_id, "2025-03-01", 100, period_label="2025-03"
    )
    payment_id, receipt = raw_payment(books, unit_id, "2025-03-01", 100)
    _, bill_entry = raw_bill(books, vendor_id, "2025-03-01", 100)
    check_constraints_now()

    # One more row like the sound one, with the columns given changed.
    def charge(**columns: Any) -> UUID:
        row = {
            "entry_id": charge_entry,
            "due_date": "2025-03-01",
            "amount_cents": 100,
            **columns,
        }
        return insert_charge(books, unit_id, **row)

    def payment(**columns: Any) -> UUID:
        row = {
            "entry_id": receipt,
            "received_date": "2025-03-01",
            "amount_cents": 100,
            **columns,
        }
        return insert_payment(books, unit_id, **row)

    def application(**columns: Any) -> UUID:
        row = {
            "entry_id": receipt,
            "effective_date": "2025-03-01",
            "amount_cents": 1,
            **columns,
        }
        return insert_application(books, unit_id, charge_id, payment_id, **row)

    def bill(**columns: Any) -> UUID:
        row = {
            "entry_id": bill_entry,
            "invoice_date": "2025-03-01",
            "amount_cents": 100,
            **columns,
        }
        return insert_bill(books, vendor_id, **row)

    refused: list[tuple[Any, dict[str, Any], str]] = [
        (charge, {"kind": "late_fee"}, "owner_charge_kind_check"),
        (charge, {"amount_cents": 0}, "owner_charge_amount_cents_check"),
        (charge, {"amount_cents": -100}, "owner_charge_amount_cents_check"),
        (charge, {"reserve_cents": -1}, "owner_charge_reserve_cents_check"),
        (charge, {"reserve_cents": 101}, "owner_charge_reserve_cents_check"),
        (
            charge,
            {"period_label": "2025-03"},
            "owner_charge_unit_kind_period_label_uniq",
        ),
        (payment, {"amount_cents": 0}, "owner_payment_amount_cents_check"),
        (payment, {"method": "cash"}, "owner_payment_method_check"),
        (payment, {"reference": ""}, "owner_payment_reference_check"),
        (payment, {"reference": "r" * 201}, "owner_payment_reference_check"),
        (application, {"amount_cents": 0}, "owner_application_amount_cents_check"),
        (application, {"amount_cents": -1}, "owner_application_amount_cents_check"),
        (bill, {"amount_cents": 0}, "vendor_bill_amount_cents_check"),
        (bill, {"invoice_number": ""}, "vendor_bill_invoice_number_check"),
        (bill, {"invoice_number": "n" * 101}, "vendor_bill_invoice_number_check"),
        (bill, {"description": ""}, "vendor_bill_description_check"),
        (bill, {"description": "d" * 201}, "vendor_bill_description_check"),
    ]
    for label in ("2025-13", "2025-Q5", "25-01", "", "2025-00", "2025-1", "2025-q1"):
        refused.append(
            (charge, {"period_label": label}, "owner_charge_period_label_check")
        )
    for insert, columns, constraint in refused:
        with pytest.raises(IntegrityError) as error, transaction.atomic():
            insert(**columns)
        assert _constraint(error.value) == constraint, columns

    # At each bound the row is accepted.
    for label in ("2025-01", "2025-12", "2025-Q1", "2025-Q4", "2025"):
        charge(period_label=label, reserve_cents=100)
    charge(reserve_cents=0, amount_cents=1)
    for method in ("ach", "check", "card"):
        payment(method=method, reference="r" * 200)
    payment(reference=None)
    payment(reference="r")
    bill(invoice_number="n" * 100, description="d" * 200)
    bill(invoice_number="n", description="d")
    # A vendor uses an invoice number once, in whatever association.
    other = new_books(world.admin)
    _, other_entry = raw_bill(other, vendor_id, "2025-03-01", 100)
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert_bill(
            other, vendor_id, other_entry, "2025-03-01", 100, invoice_number="n"
        )
    assert _constraint(error.value) == "vendor_bill_vendor_invoice_number_uniq"
    # No column but the reference may be null.
    for insert, column in (
        (charge, "period_label"),
        (charge, "due_date"),
        (charge, "reserve_cents"),
        (charge, "entry_id"),
        (payment, "method"),
        (payment, "entry_id"),
        (application, "effective_date"),
        (application, "entry_id"),
        (bill, "invoice_number"),
        (bill, "description"),
        (bill, "expense_account_id"),
    ):
        missing: dict[str, Any] = {column: None}
        with pytest.raises(IntegrityError) as error, transaction.atomic():
            insert(**missing)
        assert _column(error.value) == column


@pytest.mark.django_db
def test_documents_stay_inside_one_association(world: World) -> None:
    """A document cannot name a unit, an entry or an expense account of
    another association of its own company."""
    books, other = new_books(world.admin), new_books(world.admin)
    unit_id = world.fresh_unit(books.association_id)
    other_unit = world.fresh_unit(other.association_id)
    vendor_id = world.company.vendor_id
    charge_id, charge_entry = raw_charge(books, unit_id, "2025-03-01", 100)
    payment_id, receipt = raw_payment(books, unit_id, "2025-03-01", 100)
    _, other_charge_entry = raw_charge(other, other_unit, "2025-03-01", 100)
    _, other_bill_entry = raw_bill(other, vendor_id, "2025-03-01", 100)
    check_constraints_now()

    attempts: list[tuple[str, Any, tuple[Any, ...], dict[str, Any]]] = [
        (
            "owner_charge_unit_id_same_association",
            insert_charge,
            (books, other_unit, charge_entry, "2025-03-01", 100),
            {},
        ),
        (
            "owner_charge_entry_id_same_association",
            insert_charge,
            (books, unit_id, other_charge_entry, "2025-03-01", 100),
            {},
        ),
        (
            "owner_payment_unit_id_same_association",
            insert_payment,
            (books, other_unit, receipt, "2025-03-01", 100),
            {},
        ),
        (
            "owner_payment_entry_id_same_association",
            insert_payment,
            (books, unit_id, other_charge_entry, "2025-03-01", 100),
            {},
        ),
        (
            "owner_application_entry_id_same_association",
            insert_application,
            (
                books,
                unit_id,
                charge_id,
                payment_id,
                other_charge_entry,
                "2025-03-01",
                1,
            ),
            {},
        ),
        (
            "vendor_bill_expense_account_id_same_association",
            insert_bill,
            (books, vendor_id, charge_entry, "2025-03-01", 100),
            {"expense_account_id": other.accounts["expense_landscaping"].id},
        ),
        (
            "vendor_bill_entry_id_same_association",
            insert_bill,
            (books, vendor_id, other_bill_entry, "2025-03-01", 100),
            {},
        ),
    ]
    for constraint, insert, arguments, columns in attempts:
        with pytest.raises(IntegrityError) as error, transaction.atomic():
            insert(*arguments, **columns)
        assert _constraint(error.value) == constraint
    # A vendor is the company's, not an association's: the same vendor is
    # billed in both.
    insert_bill(books, vendor_id, charge_entry, "2025-03-01", 100)
