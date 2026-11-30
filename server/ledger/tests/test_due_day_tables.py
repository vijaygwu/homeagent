"""The table of the due days a person gave a bill, in the database itself
(docs/specs/w1-when-it-is-due.md, W1-10 and W1-11): it is append-only for
every role, it is fenced, and its columns and references keep a row well
formed and inside one association. Checked with rows written by raw SQL,
around the command.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import IntegrityError, ProgrammingError, transaction

from actions.tests.world import World
from conftest import ApiClient, TwoCompanies, run_command, staff_actor
from ledger.models import VendorBillDueDay
from ledger.tests.books import Books, new_books, run_sql
from ledger.tests.payments import new_bill
from ledger.tests.test_document_tables import OWNER_COMPANY, _owner_documents
from tenancy.context import set_company
from tenancy.tests.test_fence import FENCED_TABLES, SAME_COMPANY_REFERENCES

TABLE = "vendor_bill_due_day"
RECORD = "record_vendor_bill_due_day"


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def _rows(using: str = "default") -> list[tuple[Any, ...]]:
    return run_sql(f"SELECT * FROM {TABLE} ORDER BY id", using=using)


def insert_due_day(
    company_id: UUID,
    association_id: UUID,
    bill_id: UUID,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    """Insert a row of the table by raw SQL, recorded by the system actor
    unless `columns` says otherwise. `columns` overrides any column."""
    row: dict[str, Any] = {
        "company_id": company_id,
        "association_id": association_id,
        "bill_id": bill_id,
        "due_date": "2025-04-01",
        "recorded_by_type": "system",
        "recorded_by_id": None,
        **columns,
    }
    names = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    ((row_id,),) = run_sql(
        f"INSERT INTO {TABLE} ({names}) VALUES ({marks}) RETURNING id",
        list(row.values()),
        using,
    )
    assert isinstance(row_id, UUID)
    return row_id


# --- W1-10: append-only ----------------------------------------------------------


@pytest.mark.django_db
def test_a_due_day_cannot_be_changed_by_the_app_role(
    two_companies: TwoCompanies,
) -> None:
    """protects=W1-10 and due-day rule 2: a due day that was recorded
    stays, and a newer one is a new row;
    fails_when=the app role can `UPDATE`, `DELETE` or `TRUNCATE` a row of
    the table, by raw SQL or through the ORM, or holds a privilege on it
    beside SELECT and INSERT;
    no_claim=the fixture's one row of company A; the owner role is held
    by the two tests below.
    """
    a = two_companies.a
    set_company(a.id)
    assert run_sql("SELECT current_user") == [("homeagent_app",)]
    stored = _rows()
    assert [row[0] for row in stored] == [a.bill_due_day_id]
    for sql in (
        f"UPDATE {TABLE} SET due_date = DATE '2025-03-01'",
        f"UPDATE {TABLE} SET recorded_by_type = 'system', recorded_by_id = NULL",
        f"UPDATE {TABLE} SET bill_id = bill_id",
        f"DELETE FROM {TABLE}",
        f"TRUNCATE {TABLE}",
        f"TRUNCATE {TABLE} CASCADE",
    ):
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            run_sql(sql)
    with pytest.raises(ProgrammingError), transaction.atomic():
        VendorBillDueDay.objects.update(due_date="2025-03-01")
    # Nothing references the table, so the ORM gets as far as the database.
    with pytest.raises(ProgrammingError), transaction.atomic():
        VendorBillDueDay.objects.all().delete()
    assert _rows() == stored
    granted = sorted(
        str(privilege)
        for (privilege,) in run_sql(
            "SELECT privilege_type FROM information_schema.role_table_grants "
            "WHERE grantee = 'homeagent_app' AND table_name = %s",
            [TABLE],
        )
    )
    assert granted == ["INSERT", "SELECT"]


@pytest.mark.django_db(databases=["default", "owner"])
def test_a_due_day_cannot_be_changed_by_the_owner_role() -> None:
    """protects=W1-10: the owner role, which holds every privilege, is
    refused an `UPDATE` and a `DELETE` of a due day by the table's trigger;
    fails_when=the row-level trigger is missing, disabled or on another
    function;
    no_claim=one row, written through the owner alias; the owner role's
    `TRUNCATE` is the next test's, which inserts no row.
    """
    bill_id = _owner_documents()["vendor_bill"]
    ((association_id,),) = run_sql(
        "SELECT association_id FROM vendor_bill WHERE id = %s", [bill_id], "owner"
    )
    row_id = insert_due_day(OWNER_COMPANY, association_id, bill_id, using="owner")
    assert run_sql("SELECT current_user", using="owner") == [("homeagent_owner",)]
    stored = _rows("owner")
    assert [row[0] for row in stored] == [row_id]
    for sql in (
        f"UPDATE {TABLE} SET due_date = DATE '2025-03-01' WHERE id = %s",
        f"UPDATE {TABLE} SET created_at = now() WHERE id = %s",
        f"UPDATE {TABLE} SET association_id = association_id WHERE id = %s",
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
    assert _rows("owner") == stored


@pytest.mark.django_db(databases=["default", "owner"])
def test_the_owner_role_cannot_truncate_the_due_days() -> None:
    """protects=W1-10: the table cannot be emptied, by any role;
    fails_when=the owner role's `TRUNCATE` of the table is taken, alone or
    with `CASCADE`, or is refused by anything but the table's own trigger;
    no_claim=no fixture and no insert in this test: a truncate in the
    transaction of an insert fails earlier, on pending trigger events.
    Nothing references the table, so a truncate of it alone reaches its
    trigger; a truncate of the bills that names it is held where the bills
    are, in test_document_tables.py and test_database_rules.py.
    """
    assert run_sql("SELECT current_user", using="owner") == [("homeagent_owner",)]
    for sql in (f"TRUNCATE {TABLE}", f"TRUNCATE {TABLE} CASCADE"):
        with (
            pytest.raises(ProgrammingError, match=f"{TABLE} is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")


@pytest.mark.django_db
def test_the_table_has_its_two_triggers_and_its_fence_forced() -> None:
    """protects=W1-10 and W1-11: the table has its two append-only
    triggers, enabled, on the ledger's function that raises for every
    role, and its fence is on and forced, with the one policy every fenced
    table has;
    fails_when=a trigger is missing, disabled or on another function, row
    security is off or not forced, or the policy is missing;
    no_claim=the catalogue alone; what the triggers and the fence refuse is
    held by the tests beside this one.
    """
    triggers = run_sql(
        "SELECT t.tgname, t.tgenabled, p.proname FROM pg_trigger t "
        "JOIN pg_class c ON c.oid = t.tgrelid JOIN pg_proc p ON p.oid = t.tgfoid "
        "WHERE NOT t.tgisinternal AND c.relname = %s ORDER BY 1",
        [TABLE],
    )
    assert triggers == [
        (f"{TABLE}_immutable", "O", "ledger_append_only"),
        (f"{TABLE}_no_truncate", "O", "ledger_append_only"),
    ]
    assert run_sql(
        "SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE relname = %s",
        [TABLE],
    ) == [(True, True)]
    policies = run_sql(
        "SELECT policyname FROM pg_policies WHERE tablename = %s", [TABLE]
    )
    assert policies == [("tenant_isolation",)]


@pytest.mark.django_db
def test_the_database_refuses_a_due_day_that_is_not_well_formed(
    world: World, books: Books, two_companies: TwoCompanies
) -> None:
    """protects=W1-10 and ledger rule 8: a row of the table names an actor
    of one of the three kinds, with an id exactly when it is not the
    system, and a bill of its own company and of its own association;
    fails_when=a `recorded_by_type` outside the three is taken, a system
    row with an id or a staff row with none, a bill of another company, or
    a bill of another association of the same company;
    no_claim=a due day before the invoice day, which the command refuses
    and the database does not (the spec's known limits); rows written by
    raw SQL as the app role.
    """
    a, b = world.company, two_companies.b
    admin = world.admin
    bill_id = new_bill(admin, books, a.vendor_id, 500, "2025-03-01")
    # A second association of company A, with a bill of its own.
    other = new_books(admin)
    other_bill = new_bill(admin, other, a.vendor_id, 700, "2025-03-02")
    set_company(b.id)
    ((b_bill, b_association),) = run_sql("SELECT id, association_id FROM vendor_bill")
    set_company(a.id)
    stored = _rows()

    sound = (books.company_id, books.association_id, bill_id)

    def refused(constraints: set[str], *row: Any, **columns: Any) -> None:
        with pytest.raises(IntegrityError) as error, transaction.atomic():
            insert_due_day(*row, **columns)
        assert _constraint(error.value) in constraints, (constraints, columns)

    # The actor.
    refused(
        {"vendor_bill_due_day_recorded_by_type_check"},
        *sound,
        recorded_by_type="robot",
        recorded_by_id=uuid4(),
    )
    refused(
        {"vendor_bill_due_day_recorded_by_id_check"},
        *sound,
        recorded_by_type="system",
        recorded_by_id=uuid4(),
    )
    for kind in ("staff", "agent"):
        refused(
            {"vendor_bill_due_day_recorded_by_id_check"},
            *sound,
            recorded_by_type=kind,
            recorded_by_id=None,
        )
    # A bill of another company: a reference that is checked for the
    # company is checked for the association as well, and either may be
    # the one that speaks.
    refused(
        {
            "vendor_bill_due_day_bill_id_same_company",
            "vendor_bill_due_day_bill_id_same_association",
        },
        books.company_id,
        books.association_id,
        b_bill,
    )
    # An association of another company.
    refused(
        {
            "vendor_bill_due_day_association_id_same_company",
            "vendor_bill_due_day_bill_id_same_association",
        },
        books.company_id,
        b_association,
        bill_id,
    )
    # A bill of another association of the same company, both ways: only
    # the reference of three columns refuses it.
    refused(
        {"vendor_bill_due_day_bill_id_same_association"},
        books.company_id,
        books.association_id,
        other_bill,
    )
    refused(
        {"vendor_bill_due_day_bill_id_same_association"},
        books.company_id,
        other.association_id,
        bill_id,
    )
    # A bill that is none.
    with pytest.raises(IntegrityError), transaction.atomic():
        insert_due_day(books.company_id, books.association_id, uuid4())
        run_sql("SET CONSTRAINTS ALL IMMEDIATE")
    assert _rows() == stored

    # The rows that are sound are taken: by the system, by a staff member
    # and by an agent, and a second one for the same bill.
    made = [
        insert_due_day(*sound),
        insert_due_day(*sound, recorded_by_type="staff", recorded_by_id=world.admin.id),
        insert_due_day(*sound, recorded_by_type="agent", recorded_by_id=world.agent.id),
        insert_due_day(other.company_id, other.association_id, other_bill),
    ]
    run_sql("SET CONSTRAINTS ALL IMMEDIATE")
    run_sql("SET CONSTRAINTS ALL DEFERRED")
    assert sorted(row[0] for row in _rows()) == sorted(
        [*(row[0] for row in stored), *made]
    )


# --- W1-11: the fence --------------------------------------------------------------


def _due_days(company_id: UUID) -> list[tuple[Any, ...]]:
    set_company(company_id)
    return _rows()


@pytest.mark.django_db
def test_the_table_is_fenced(two_companies: TwoCompanies) -> None:
    """protects=W1-11 and ledger rule 8: a due day never crosses a
    company;
    fails_when=the fence's lists lack the table or one of its two
    references; the fixture's row is not the one the spec names; with one
    company set a row of the other is seen, by raw SQL or through the
    bills list; a row with another company's id is taken, or one that
    names another company's bill; the fence is not forced; or the command,
    given the other company's bill, ends anything but `not_found` or
    changes a row of either company;
    no_claim=the two companies of the fixture, each with its one row; the
    fence's own tests, which pass with the table in their lists, hold
    every fenced table to its rows.
    """
    a, b = two_companies.a, two_companies.b
    assert FENCED_TABLES[TABLE] == ("company_id", 1)
    assert {
        (TABLE, "association_id", "association"),
        (TABLE, "bill_id", "vendor_bill"),
    } <= SAME_COMPANY_REFERENCES
    assert run_sql(
        "SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE relname = %s",
        [TABLE],
    ) == [(True, True)]

    for mine, other in ((a, b), (b, a)):
        set_company(mine.id)
        # The fixture's row: the first association's one bill, due
        # 2025-02-04, recorded by the admin.
        assert run_sql(
            f"SELECT id, company_id, association_id, bill_id, due_date::text, "
            f"recorded_by_type, recorded_by_id FROM {TABLE}"
        ) == [
            (
                mine.bill_due_day_id,
                mine.id,
                mine.association_ids[0],
                mine.bill_id,
                "2025-02-04",
                "staff",
                mine.admin_id,
            )
        ]
        # None of the other company's rows is seen.
        assert run_sql(f"SELECT 1 FROM {TABLE} WHERE company_id = %s", [other.id]) == []
        assert (
            run_sql(f"SELECT 1 FROM {TABLE} WHERE id = %s", [other.bill_due_day_id])
            == []
        )
        assert not VendorBillDueDay.objects.filter(pk=other.bill_due_day_id).exists()
        assert not VendorBillDueDay.objects.filter(bill_id=other.bill_id).exists()
        # Through the bills list: its own bill with its stored day, and no
        # list of the other company's association.
        client = ApiClient()
        assert client.login(mine.admin_email).status_code == 200
        own = client.get(f"/api/associations/{mine.association_ids[0]}/bills")
        assert own.status_code == 200
        assert [
            (item["id"], item["due_date"], item["due_stored"])
            for item in own.json()["items"]
        ] == [(str(mine.bill_id), "2025-02-04", True)]
        for status in ("waiting", "paid"):
            theirs = client.get(
                f"/api/associations/{other.association_ids[0]}/bills",
                {"status": status},
            )
            assert theirs.status_code == 404, status
        assert (
            client.get(
                f"/api/associations/{other.association_ids[0]}/bills/summary",
                {"on": "2025-03-01"},
            ).status_code
            == 404
        )

    # A row with the other company's id, and one that names its bill.
    set_company(a.id)
    with (
        pytest.raises(ProgrammingError, match="row-level security"),
        transaction.atomic(),
    ):
        insert_due_day(b.id, b.association_ids[0], b.bill_id)
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert_due_day(a.id, a.association_ids[0], b.bill_id)
    assert _constraint(error.value) in {
        "vendor_bill_due_day_bill_id_same_company",
        "vendor_bill_due_day_bill_id_same_association",
    }

    # The command with the other company's bill ends `not_found`, both
    # ways, and changes no row of either company.
    before = {company.id: _due_days(company.id) for company in (a, b)}
    for mine, other in ((a, b), (b, a)):
        set_company(mine.id)
        bills = run_sql("SELECT * FROM vendor_bill ORDER BY id")
        outcome = run_command(
            RECORD,
            {"bill_id": str(other.bill_id), "due_date": "2025-03-15"},
            staff_actor(mine.admin_id),
        )
        assert (outcome.outcome, outcome.error_code) == (
            "rejected_invalid",
            "not_found",
        )
        assert run_sql("SELECT * FROM vendor_bill ORDER BY id") == bills
    assert {company.id: _due_days(company.id) for company in (a, b)} == before
    # Its own bill is taken, and is its own company's row alone.
    set_company(a.id)
    recorded = run_command(
        RECORD,
        {"bill_id": str(a.bill_id), "due_date": "2025-03-15"},
        staff_actor(a.admin_id),
    )
    assert recorded.outcome == "executed"
    assert len(_due_days(a.id)) == 2
    assert _due_days(b.id) == before[b.id]
