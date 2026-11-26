"""The two tables behind a bill's approval and payment, in the database
itself (L6-13): they are append-only for every role, they are fenced, a bill
has at most one row in each, and their columns and references keep a row
well formed and inside one association. Checked with rows written by raw
SQL, around the commands.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import IntegrityError, ProgrammingError, transaction

from actions.tests.world import World
from conftest import TwoCompanies
from ledger.models import (
    ENTRY_KINDS,
    Account,
    VendorBill,
    VendorBillApproval,
    VendorPayment,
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
from ledger.tests.documents import new_vendor, raw_bill
from ledger.tests.payments import (
    PAYMENT_TABLES,
    insert_approval,
    insert_vendor_payment,
    new_bill,
    raw_payment_entry,
    raw_vendor_payment,
)
from ledger.tests.test_document_tables import OWNER_COMPANY, _owner_documents
from tenancy.context import set_company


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
        for table in PAYMENT_TABLES
    }


def _refused(constraint: str, insert: Any, *arguments: Any, **columns: Any) -> None:
    """The insert is refused by the constraint with that name, and leaves
    the transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert(*arguments, **columns)
    assert _constraint(error.value) == constraint, (constraint, columns)


# --- Append-only --------------------------------------------------------------


@pytest.mark.django_db
def test_approvals_and_payments_cannot_be_changed_by_the_app_role(
    books: Books,
) -> None:
    """The app role cannot `UPDATE`, `DELETE` or `TRUNCATE` an approval or a
    payment of a bill, by raw SQL or through the ORM."""
    assert _current_user() == "homeagent_app"
    stored = _rows()
    assert all(len(rows) == 1 for rows in stored.values())
    attempts = [
        "UPDATE vendor_bill_approval SET approved_on = '2025-03-01'",
        "UPDATE vendor_bill_approval SET approved_by_type = 'system'",
        "DELETE FROM vendor_bill_approval",
        "TRUNCATE vendor_bill_approval",
        "TRUNCATE vendor_bill_approval CASCADE",
        "UPDATE vendor_payment SET amount_cents = 1",
        "UPDATE vendor_payment SET paid_date = '2025-03-01'",
        "UPDATE vendor_payment SET check_number = 2",
        "DELETE FROM vendor_payment",
        "TRUNCATE vendor_payment",
        "TRUNCATE vendor_payment CASCADE",
        "TRUNCATE vendor_bill_approval, vendor_payment",
    ]
    for sql in attempts:
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            run_sql(sql)
    with pytest.raises(ProgrammingError), transaction.atomic():
        VendorBillApproval.objects.update(approved_on="2025-03-01")
    with pytest.raises(ProgrammingError), transaction.atomic():
        VendorPayment.objects.update(amount_cents=1)
    # Nothing references either table, so the ORM gets as far as the
    # database.
    for model in (VendorBillApproval, VendorPayment):
        with pytest.raises(ProgrammingError), transaction.atomic():
            model._default_manager.all().delete()
    assert _rows() == stored


def _owner_approval_and_payment() -> dict[str, UUID]:
    """A company with one bill, its approval and its payment, written
    through the owner alias. Returns the id of the row in each of the two
    tables."""
    bill_id = _owner_documents()["vendor_bill"]
    ((association_id, vendor_id, entry_id),) = run_sql(
        "SELECT association_id, vendor_id, entry_id FROM vendor_bill WHERE id = %s",
        [bill_id],
        "owner",
    )
    ((cash_id,),) = run_sql(
        "SELECT id FROM ledger_account WHERE association_id = %s "
        "AND role = 'operating_cash'",
        [association_id],
        "owner",
    )
    # The same shape the raw-SQL helpers take for the default connection.
    books = Books(
        OWNER_COMPANY, association_id, {"operating_cash": Account(id=cash_id)}, {}
    )
    approval_id = insert_approval(books, bill_id, "2025-03-10", using="owner")
    # The database does not ask what kind of entry a payment points at.
    payment_id = insert_vendor_payment(
        books,
        bill_id,
        vendor_id,
        entry_id,
        "2025-03-10",
        50,
        using="owner",
        paid_by_type="staff",
        paid_by_id=uuid4(),
    )
    check_constraints_now(using="owner")
    return {"vendor_bill_approval": approval_id, "vendor_payment": payment_id}


@pytest.mark.django_db(databases=["default", "owner"])
def test_approvals_and_payments_cannot_be_changed_by_the_owner_role() -> None:
    """The owner role, which holds every privilege, is refused an `UPDATE`
    and a `DELETE` on each of the two tables by their triggers."""
    row_ids = _owner_approval_and_payment()
    assert _current_user("owner") == "homeagent_owner"
    assert set(row_ids) == set(PAYMENT_TABLES)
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
        "UPDATE vendor_bill_approval SET approved_on = '2025-03-11'",
        "UPDATE vendor_payment SET amount_cents = 1",
        "UPDATE vendor_payment SET paid_date = '2025-03-11'",
    ):
        with (
            pytest.raises(ProgrammingError, match="is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")
    assert _rows("owner") == stored


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_truncate_approvals_and_payments() -> None:
    """The owner role is refused a `TRUNCATE` of each of the two tables by
    their triggers."""
    # No fixture and no insert in this test, for the reason given in
    # test_owner_role_cannot_truncate_the_journal.
    assert _current_user("owner") == "homeagent_owner"
    for sql in (
        "TRUNCATE vendor_bill_approval",
        "TRUNCATE vendor_payment",
        "TRUNCATE vendor_bill_approval, vendor_payment",
        "TRUNCATE vendor_bill_approval CASCADE",
        "TRUNCATE vendor_payment CASCADE",
        "TRUNCATE vendor_bill CASCADE",
    ):
        with (
            pytest.raises(ProgrammingError, match="is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")


@pytest.mark.django_db
def test_payment_triggers_and_privileges_exist() -> None:
    """Each of the two tables has its two append-only triggers, enabled,
    and the app role holds SELECT and INSERT on it and nothing else."""
    triggers = run_sql(
        "SELECT tgrelid::regclass::text, tgname, tgenabled, p.proname "
        "FROM pg_trigger t JOIN pg_proc p ON p.oid = t.tgfoid "
        "WHERE tgrelid::regclass::text = ANY(%s) AND NOT tgisinternal "
        "ORDER BY 1, 2",
        [list(PAYMENT_TABLES)],
    )
    assert triggers == [
        (table, f"{table}_{suffix}", "O", "ledger_append_only")
        for table in sorted(PAYMENT_TABLES)
        for suffix in ("immutable", "no_truncate")
    ]
    grants: dict[str, list[str]] = {table: [] for table in PAYMENT_TABLES}
    for table, privilege in run_sql(
        "SELECT table_name, privilege_type FROM information_schema.role_table_grants "
        "WHERE table_name = ANY(%s) AND grantee = 'homeagent_app' ORDER BY 1, 2",
        [list(PAYMENT_TABLES)],
    ):
        grants[table].append(privilege)
    assert grants == {table: ["INSERT", "SELECT"] for table in PAYMENT_TABLES}


# --- The fence ----------------------------------------------------------------


@pytest.mark.django_db
def test_another_companys_approvals_and_payments_are_invisible_and_unwritable(
    world: World, books: Books, two_companies: TwoCompanies
) -> None:
    """With company A set, no approval or payment of company B is visible,
    none can be written under B's company id, and a row of A cannot name a
    bill, a vendor, a cash account or an entry of B."""
    a, b = world.company, two_companies.b
    set_company(b.id)
    theirs = books_of(b.association_ids[0])
    b_rows = _rows()
    assert all(len(rows) == 1 for rows in b_rows.values())
    b_payment = VendorPayment.objects.get()
    b_bill = VendorBill.objects.get()

    set_company(a.id)
    for table in PAYMENT_TABLES:
        assert run_sql(f"SELECT 1 FROM {table} WHERE company_id = %s", [b.id]) == []
        seen = [row[0] for row in run_sql(f"SELECT company_id FROM {table}")]
        assert seen == [a.id], table
    for model in (VendorBillApproval, VendorPayment):
        assert not model._default_manager.filter(company_id=b.id).exists()
    assert not VendorPayment.objects.filter(pk=b_payment.id).exists()

    # Under B's company id, with B's own rows: the fence refuses the insert.
    with (
        pytest.raises(ProgrammingError, match="row-level security"),
        transaction.atomic(),
    ):
        insert_approval(theirs, b_bill.id, "2025-03-01")
    with (
        pytest.raises(ProgrammingError, match="row-level security"),
        transaction.atomic(),
    ):
        insert_vendor_payment(
            theirs, b_bill.id, b.vendor_id, b_payment.entry_id, "2025-03-01", 12_500
        )

    # Under A's company id, naming one row of B: the composite references
    # refuse it, though a plain foreign key would not. A's own bill is new,
    # so that nothing else stands in the way.
    vendor_id = a.vendor_id
    bill_id = new_bill(world.admin, books, vendor_id, 500, "2025-03-01")
    entry_id = raw_payment_entry(books, vendor_id, "2025-03-05", 500)
    sound = (books, bill_id, vendor_id, entry_id, "2025-03-05", 500)
    # A reference that is checked for the company is checked for the
    # association as well, and any of the row's references that B's row
    # breaks may be the one that speaks.
    same_association = {
        "vendor_payment_bill_id_same_association",
        "vendor_payment_cash_account_id_same_association",
        "vendor_payment_entry_id_same_association",
    }
    cross: list[tuple[set[str], Any, tuple[Any, ...], dict[str, Any]]] = [
        (
            {
                "vendor_bill_approval_bill_id_same_company",
                "vendor_bill_approval_bill_id_same_association",
            },
            insert_approval,
            (books, b_bill.id, "2025-03-01"),
            {},
        ),
        (
            {
                "vendor_bill_approval_association_id_same_company",
                "vendor_bill_approval_bill_id_same_association",
            },
            insert_approval,
            (books, bill_id, "2025-03-01"),
            {"association_id": b.association_ids[0]},
        ),
        (
            {
                "vendor_payment_bill_id_same_company",
                "vendor_payment_bill_id_same_association",
            },
            insert_vendor_payment,
            sound,
            {"bill_id": b_bill.id},
        ),
        (
            {"vendor_payment_vendor_id_same_company"},
            insert_vendor_payment,
            sound,
            {"vendor_id": b.vendor_id},
        ),
        (
            {
                "vendor_payment_cash_account_id_same_company",
                "vendor_payment_cash_account_id_same_association",
            },
            insert_vendor_payment,
            sound,
            {"cash_account_id": theirs.accounts["operating_cash"].id},
        ),
        (
            {
                "vendor_payment_entry_id_same_company",
                "vendor_payment_entry_id_same_association",
            },
            insert_vendor_payment,
            sound,
            {"entry_id": b_payment.entry_id},
        ),
        (
            {"vendor_payment_association_id_same_company", *same_association},
            insert_vendor_payment,
            sound,
            {"association_id": b.association_ids[0]},
        ),
    ]
    for constraints, insert, arguments, columns in cross:
        with pytest.raises(IntegrityError) as error, transaction.atomic():
            insert(*arguments, **columns)
        assert _constraint(error.value) in constraints, constraints
    # The same rows with nothing of B's are accepted.
    insert_approval(books, bill_id, "2025-03-01")
    insert_vendor_payment(*sound)
    check_constraints_now()

    set_company(b.id)
    assert _rows() == b_rows


# --- Once per bill, and inside one association --------------------------------


@pytest.mark.django_db
def test_a_bill_is_approved_once_and_paid_once_in_the_database(world: World) -> None:
    """A second approval, and a second payment, of one bill inserted by raw
    SQL is refused by the database, whatever else differs."""
    books = new_books(world.admin, operating=10_000)
    vendor_id = world.company.vendor_id
    bill_id = new_bill(world.admin, books, vendor_id, 500, "2025-03-01")
    insert_approval(books, bill_id, "2025-03-02")
    raw_vendor_payment(books, bill_id, vendor_id, "2025-03-05", 500)
    check_constraints_now()

    _refused(
        "vendor_bill_approval_bill_uniq", insert_approval, books, bill_id, "2025-03-02"
    )
    _refused(
        "vendor_bill_approval_bill_uniq",
        insert_approval,
        books,
        bill_id,
        "2025-04-01",
        approved_by_type="staff",
        approved_by_id=world.staff_ids["manager"],
    )
    other_entry = raw_payment_entry(books, vendor_id, "2025-03-06", 500)
    _refused(
        "vendor_payment_bill_uniq",
        insert_vendor_payment,
        books,
        bill_id,
        vendor_id,
        other_entry,
        "2025-03-06",
        500,
    )
    _refused(
        "vendor_payment_bill_uniq",
        insert_vendor_payment,
        books,
        bill_id,
        vendor_id,
        other_entry,
        "2025-03-06",
        500,
        method="ach",
        check_number=None,
        reference="ACH-SECOND",
    )
    assert VendorBillApproval.objects.filter(bill_id=bill_id).count() == 1
    assert VendorPayment.objects.filter(bill_id=bill_id).count() == 1
    # Another bill takes the same rows.
    other_bill = new_bill(world.admin, books, vendor_id, 500, "2025-03-01")
    insert_approval(books, other_bill, "2025-03-02")
    insert_vendor_payment(books, other_bill, vendor_id, other_entry, "2025-03-06", 500)
    check_constraints_now()


@pytest.mark.django_db
def test_approvals_and_payments_stay_inside_one_association(world: World) -> None:
    """An approval or a payment that names a bill of another association is
    refused, and so is a payment whose cash account or entry is another
    association's."""
    vendor_id = world.company.vendor_id
    books = new_books(world.admin, operating=10_000)
    other = new_books(world.admin, operating=10_000)
    bill_id = new_bill(world.admin, books, vendor_id, 500, "2025-03-01")
    other_bill = new_bill(world.admin, other, vendor_id, 500, "2025-03-01")
    entry_id = raw_payment_entry(books, vendor_id, "2025-03-05", 500)
    other_entry = raw_payment_entry(other, vendor_id, "2025-03-05", 500)
    check_constraints_now()
    sound = (books, bill_id, vendor_id, entry_id, "2025-03-05", 500)

    _refused(
        "vendor_bill_approval_bill_id_same_association",
        insert_approval,
        books,
        other_bill,
        "2025-03-02",
    )
    _refused(
        "vendor_bill_approval_bill_id_same_association",
        insert_approval,
        other,
        bill_id,
        "2025-03-02",
    )
    crossing: dict[str, dict[str, Any]] = {
        "vendor_payment_bill_id_same_association": {"bill_id": other_bill},
        "vendor_payment_cash_account_id_same_association": {
            "cash_account_id": other.accounts["operating_cash"].id
        },
        "vendor_payment_entry_id_same_association": {"entry_id": other_entry},
    }
    for constraint, columns in crossing.items():
        _refused(constraint, insert_vendor_payment, *sound, **columns)
    # A row wholly of the other association, for this association's bill.
    _refused(
        "vendor_payment_bill_id_same_association",
        insert_vendor_payment,
        other,
        bill_id,
        vendor_id,
        other_entry,
        "2025-03-05",
        500,
    )
    assert not VendorPayment.objects.filter(
        association_id__in=(books.association_id, other.association_id)
    ).exists()
    # Each association's own rows are accepted.
    insert_approval(books, bill_id, "2025-03-02")
    insert_vendor_payment(*sound)
    insert_approval(other, other_bill, "2025-03-02")
    insert_vendor_payment(other, other_bill, vendor_id, other_entry, "2025-03-05", 500)
    check_constraints_now()
    # The wider key on vendor_bill is what the two references point at.
    assert run_sql(
        "SELECT 1 FROM pg_constraint WHERE conname = "
        "'vendor_bill_company_association_id_uniq' AND contype = 'u'"
    ) == [(1,)]


# --- Columns ------------------------------------------------------------------


@pytest.mark.django_db
def test_payment_and_approval_columns_follow_their_rules(world: World) -> None:
    """Each column rule of the two tables is a constraint: an amount above
    zero, the method, a check with a number from 1 to 999,999,999 and no
    reference, a bank transfer with a reference of 1 to 100 characters and
    no check number, an actor's id that is null exactly for the system
    actor, and a check number and a reference used once on a cash account.
    A value at each bound is accepted, and a null collides with nothing."""
    books = new_books(world.admin, operating=100_000, reserve=100_000)
    vendor_id = world.company.vendor_id
    staff_id = world.staff_ids["accountant"]
    bills = iter(
        [new_bill(world.admin, books, vendor_id, 500, "2025-03-01") for _ in range(13)]
    )
    entry_id = raw_payment_entry(books, vendor_id, "2025-03-05", 500)
    check_constraints_now()

    def payment(**columns: Any) -> UUID:
        """One more payment like a sound one, with the columns given
        changed. Every accepted row is for a bill of its own."""
        return insert_vendor_payment(
            books, next(bills), vendor_id, entry_id, "2025-03-05", 500, **columns
        )

    def refused(constraint: str, **columns: Any) -> None:
        with pytest.raises(IntegrityError) as error, transaction.atomic():
            insert_vendor_payment(
                books, uuid4(), vendor_id, entry_id, "2025-03-05", 500, **columns
            )
        assert _constraint(error.value) == constraint, columns

    ach = {"method": "ach", "check_number": None}
    fields = "vendor_payment_method_fields_check"
    refused("vendor_payment_amount_cents_check", amount_cents=0)
    refused("vendor_payment_amount_cents_check", amount_cents=-500)
    refused("vendor_payment_method_check", method="card")
    refused("vendor_payment_method_check", method="CHECK")
    # A check: a number in range and no reference.
    refused(fields, check_number=None)
    refused(fields, check_number=0)
    refused(fields, check_number=-1)
    refused(fields, check_number=1_000_000_000)
    refused(fields, reference="ACH-1")
    # A bank transfer: a reference of 1 to 100 characters and no number.
    refused(fields, **ach, reference=None)
    refused(fields, **ach, reference="")
    refused(fields, **ach, reference="r" * 101)
    refused(fields, method="ach", check_number=7, reference="ACH-1")
    refused(fields, method="ach", check_number=7, reference=None)
    # Who paid.
    refused(
        "vendor_payment_paid_by_type_check", paid_by_type="robot", paid_by_id=staff_id
    )
    refused(
        "vendor_payment_paid_by_id_check", paid_by_type="system", paid_by_id=staff_id
    )
    refused("vendor_payment_paid_by_id_check", paid_by_type="staff", paid_by_id=None)
    refused("vendor_payment_paid_by_id_check", paid_by_type="agent", paid_by_id=None)

    # The bounds, and each kind of payer.
    payment(check_number=1, amount_cents=1)
    payment(check_number=999_999_999, paid_by_type="staff", paid_by_id=staff_id)
    payment(**ach, reference="r", paid_by_type="agent", paid_by_id=uuid4())
    payment(**ach, reference="r" * 100)

    # A check number and a reference are used once on a cash account.
    payment(check_number=4001)
    refused("vendor_payment_cash_account_check_number_uniq", check_number=4001)
    payment(**ach, reference="ACH-4001")
    refused("vendor_payment_cash_account_reference_uniq", **ach, reference="ACH-4001")
    # On the other fund's cash account both are free.
    reserve = {"cash_account_id": books.accounts["reserve_cash"].id}
    payment(check_number=4001, **reserve)
    payment(**ach, reference="ACH-4001", **reserve)
    # A null does not collide with a null: two more bank transfers have no
    # check number, and two more checks no reference.
    payment(**ach, reference="ACH-4002")
    payment(check_number=4002)
    check_constraints_now()
    assert (
        VendorPayment.objects.filter(association_id=books.association_id).count() == 10
    )

    # An approval: who approved.
    bill_id = next(bills)
    for constraint, columns in (
        (
            "vendor_bill_approval_approved_by_type_check",
            {"approved_by_type": "robot", "approved_by_id": staff_id},
        ),
        (
            "vendor_bill_approval_approved_by_id_check",
            {"approved_by_type": "system", "approved_by_id": staff_id},
        ),
        (
            "vendor_bill_approval_approved_by_id_check",
            {"approved_by_type": "staff", "approved_by_id": None},
        ),
        (
            "vendor_bill_approval_approved_by_id_check",
            {"approved_by_type": "agent", "approved_by_id": None},
        ),
    ):
        _refused(constraint, insert_approval, books, bill_id, "2025-03-02", **columns)
    insert_approval(
        books, bill_id, "2025-03-02", approved_by_type="agent", approved_by_id=uuid4()
    )
    insert_approval(
        books,
        next(bills),
        "2025-03-02",
        approved_by_type="staff",
        approved_by_id=staff_id,
    )
    insert_approval(books, next(bills), "2025-03-02")
    check_constraints_now()


@pytest.mark.django_db
def test_the_journal_takes_a_vendor_payment_entry(world: World) -> None:
    """`vendor_payment` is a kind of entry the journal accepts, beside the
    seven it had, and a kind it does not know is still refused."""
    assert set(ENTRY_KINDS) >= {
        "opening",
        "general",
        "reversal",
        "assessment",
        "owner_payment",
        "prepaid_application",
        "vendor_invoice",
        "vendor_payment",
    }
    assert "vendor_refund" not in ENTRY_KINDS
    books = new_books(world.admin, operating=10_000)
    vendor_id = new_vendor(world.admin)
    raw_bill(books, vendor_id, "2025-03-01", 500)
    entry_id = raw_payment_entry(books, vendor_id, "2025-03-05", 500)
    check_constraints_now()
    assert run_sql("SELECT kind FROM journal_entry WHERE id = %s", [entry_id]) == [
        ("vendor_payment",)
    ]
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        unknown = insert_entry(books, "2025-03-05", 2, kind="vendor_refund")
        insert_line(books, unknown, 1, "operating_payable", 500, vendor_id=vendor_id)
        insert_line(books, unknown, 2, "operating_cash", -500)
    assert _constraint(error.value) == "journal_entry_kind_check"
