"""The two tables of docs/specs/v3-insurance-required.md in the database
itself (criterion 1): append-only for every role, fenced, a detail names a
certificate of its own company, and each check refuses what the spec's
table says. Checked with rows written by raw SQL, around the commands.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import IntegrityError, ProgrammingError, transaction

from conftest import TwoCompanies
from tenancy.context import set_company
from tenancy.tests.test_fence import FENCED_TABLES, SAME_COMPANY_REFERENCES
from vendors.models import MAX_ALSO_INSURED, MAX_COVER_CENTS
from vendors.tests.raw_rows import (
    INSURANCE_TABLES,
    insert_detail,
    insert_requirement,
    one_of_each,
)
from vendors.tests.support import insert_certificate, run_sql

OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000e3")
OTHER_COMPANY = UUID("01960000-0000-7000-8000-0000000000e4")


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def _owner_company(company_id: UUID) -> UUID:
    """A company of the owner alias, which cannot see what the default
    connection has not committed, with one vendor: the vendor's id."""
    set_company(company_id, using="owner")
    run_sql(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Insurance Management')",
        [company_id],
        "owner",
    )
    ((vendor_id,),) = run_sql(
        "INSERT INTO vendor (company_id, name, trade) "
        "VALUES (%s, 'Owner Insurance Plumbing', 'plumbing') RETURNING id",
        [company_id],
        "owner",
    )
    assert isinstance(vendor_id, UUID)
    return vendor_id


def _rows(using: str = "default") -> dict[str, list[tuple[Any, ...]]]:
    return {
        table: run_sql(f"SELECT * FROM {table} ORDER BY id", using=using)
        for table in INSURANCE_TABLES
    }


@pytest.mark.django_db(databases=["default", "owner"])
def test_each_check_refuses_what_the_table_says() -> None:
    """protects=criterion 1: a row of either table is well formed whoever
    writes it, the owner role among them;
    fails_when=the database accepts an amount outside its range, an amount
    with no certificate asked, a total asked that is below the amount for
    each occurrence, a name that is empty, null or overlong, an eleventh
    other insured, a second detail of a certificate, a certificate of
    another company, or an actor that does not match its id;
    no_claim=that the first day is not after the last and that workers'
    compensation has no amount are the command's to hold: the detail does
    not hold the certificate's kind or its last day.
    """
    assert run_sql("SELECT current_user", using="owner") == [("homeagent_owner",)]
    other_vendor = _owner_company(OTHER_COMPANY)
    theirs = insert_certificate(OTHER_COMPANY, other_vendor, using="owner")
    vendor_id = _owner_company(OWNER_COMPANY)

    def new_certificate() -> UUID:
        return insert_certificate(OWNER_COMPANY, vendor_id, using="owner")

    def refused(constraint: str, insert: Any, *arguments: Any, **columns: Any) -> None:
        with (
            pytest.raises(IntegrityError) as error,
            transaction.atomic(using="owner"),
        ):
            insert(*arguments, using="owner", **columns)
        assert _constraint(error.value) == constraint, columns

    company = (OWNER_COMPANY,)
    detail = (OWNER_COMPANY, new_certificate())
    for table, insert, scope, each, total in (
        (
            "liability_requirement",
            insert_requirement,
            company,
            ("least_each_cents", "least_each"),
            ("least_total_cents", "least_total"),
        ),
        (
            "vendor_insurance_detail",
            insert_detail,
            detail,
            ("each_occurrence_cents", "each"),
            ("total_cents", "total"),
        ),
    ):
        # An amount is null, or one cent to a billion dollars. The other of
        # the two is null, so that one check alone can refuse.
        for (column, name), (other, _) in ((each, total), (total, each)):
            for amount in (0, -1, MAX_COVER_CENTS + 1):
                refused(
                    f"{table}_{name}_check",
                    insert,
                    *scope,
                    **{column: amount, other: None},
                )
        refused(
            f"{table}_recorded_by_id_check", insert, *scope, recorded_by_type="staff"
        )
        refused(f"{table}_recorded_by_id_check", insert, *scope, recorded_by_id=uuid4())
        refused(
            f"{table}_recorded_by_type_check",
            insert,
            *scope,
            recorded_by_type="owner",
            recorded_by_id=uuid4(),
        )

    # An amount is asked only of a certificate, and in total no less than
    # for each occurrence.
    for least_each, least_total in ((1, None), (None, 1), (1, 1)):
        refused(
            "liability_requirement_amount_of_certificate_check",
            insert_requirement,
            *company,
            certificate_required=False,
            least_each_cents=least_each,
            least_total_cents=least_total,
        )
    refused(
        "liability_requirement_total_not_below_each_check",
        insert_requirement,
        *company,
        least_each_cents=2,
        least_total_cents=1,
    )
    for required, least_each, least_total in (
        (False, None, None),
        (True, None, None),
        (True, 1, None),
        (True, None, 1),
        (True, 5, 5),
        (True, MAX_COVER_CENTS, MAX_COVER_CENTS),
    ):
        insert_requirement(
            *company,
            using="owner",
            certificate_required=required,
            least_each_cents=least_each,
            least_total_cents=least_total,
        )

    # The names.
    for name in ("", "n" * 201):
        refused(
            "vendor_insurance_detail_insured_name_check",
            insert_detail,
            *detail,
            insured_name=name,
        )
    for names in (["n"] * (MAX_ALSO_INSURED + 1), ["A", ""], ["A", None], [None]):
        refused(
            "vendor_insurance_detail_also_insured_check",
            insert_detail,
            *detail,
            also_insured=names,
        )
    for column in ("also_insured", "insured_name", "begins_on"):
        with (
            pytest.raises(IntegrityError, match="null value"),
            transaction.atomic(using="owner"),
        ):
            insert_detail(*detail, using="owner", **{column: None})

    # A certificate of the company's own, and one detail of it. A total
    # below the amount for each occurrence is what the paper says.
    refused(
        "vendor_insurance_detail_certificate_id_same_company",
        insert_detail,
        OWNER_COMPANY,
        theirs,
    )
    insert_detail(*detail, using="owner", each_occurrence_cents=2, total_cents=1)
    refused("vendor_insurance_detail_certificate_uniq", insert_detail, *detail)
    accepted: tuple[dict[str, Any], ...] = (
        {"also_insured": []},
        {"also_insured": ["n"] * MAX_ALSO_INSURED, "insured_name": "n" * 200},
        {"each_occurrence_cents": None, "total_cents": None},
        {"each_occurrence_cents": MAX_COVER_CENTS, "total_cents": 1},
    )
    for columns in accepted:
        insert_detail(OWNER_COMPANY, new_certificate(), using="owner", **columns)


@pytest.mark.django_db
def test_the_app_role_changes_nothing(two_companies: TwoCompanies) -> None:
    """protects=criterion 1: a requirement and what stands on a certificate
    cannot be changed or removed by the app;
    fails_when=an update, a delete or a truncate of either is accepted for
    the app role;
    no_claim=the owner role is in the two tests after this one.
    """
    assert run_sql("SELECT current_user") == [("homeagent_app",)]
    set_company(two_companies.a.id)
    one_of_each(two_companies.a.id)
    stored = _rows()
    assert all(len(rows) == 1 for rows in stored.values())
    for table in INSURANCE_TABLES:
        for sql in (
            f"UPDATE {table} SET created_at = now()",
            f"DELETE FROM {table}",
            f"TRUNCATE {table}",
            f"TRUNCATE {table} CASCADE",
        ):
            with (
                pytest.raises(ProgrammingError, match="permission denied"),
                transaction.atomic(),
            ):
                run_sql(sql)
    assert _rows() == stored


@pytest.mark.django_db(databases=["default", "owner"])
def test_the_owner_role_changes_no_row() -> None:
    """protects=criterion 1: neither row is changed or deleted, even by the
    role that holds every privilege;
    fails_when=a table lacks the trigger that refuses an update or a
    delete;
    no_claim=the owner role can still drop a trigger.
    """
    _owner_company(OWNER_COMPANY)
    row_ids = one_of_each(OWNER_COMPANY, "owner")
    stored = _rows("owner")
    for table, row_id in row_ids.items():
        for sql in (
            f"UPDATE {table} SET created_at = now() WHERE id = %s",
            f"DELETE FROM {table} WHERE id = %s",
        ):
            with (
                pytest.raises(ProgrammingError, match=f"{table} is append-only"),
                transaction.atomic(using="owner"),
            ):
                run_sql(sql, [row_id], "owner")
    assert _rows("owner") == stored


@pytest.mark.django_db(databases=["default", "owner"])
def test_the_owner_role_empties_neither_table() -> None:
    """protects=criterion 1: neither table is emptied, by a truncate of it
    or by one that reaches it;
    fails_when=a `TRUNCATE` is carried out for the owner role, or is
    refused by anything but an append-only trigger;
    no_claim=no row is inserted here, since a truncate in the transaction
    of an insert fails earlier.
    """
    for sql, table in (
        *((f"TRUNCATE {table}", table) for table in INSURANCE_TABLES),
        *((f"TRUNCATE {table} CASCADE", table) for table in INSURANCE_TABLES),
        (f"TRUNCATE {', '.join(INSURANCE_TABLES)}", INSURANCE_TABLES[0]),
    ):
        with (
            pytest.raises(ProgrammingError, match=f"{table} is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")


@pytest.mark.django_db
def test_the_two_tables_have_what_the_migration_gives() -> None:
    """protects=criterion 1: the triggers, the grants, the forced fence and
    the keys of the two tables;
    fails_when=one is missing or is another;
    no_claim=the catalog is read; what each refuses is held above.
    """
    tables = list(INSURANCE_TABLES)
    assert run_sql(
        "SELECT tgrelid::regclass::text, tgname, tgenabled, p.proname "
        "FROM pg_trigger t JOIN pg_proc p ON p.oid = t.tgfoid "
        "WHERE tgrelid::regclass::text = ANY(%s) AND NOT tgisinternal "
        "ORDER BY 1, 2",
        [tables],
    ) == [
        (table, f"{table}_{suffix}", "O", "vendor_record_append_only")
        for table in tables
        for suffix in ("immutable", "no_truncate")
    ]
    assert run_sql(
        "SELECT table_name, privilege_type "
        "FROM information_schema.role_table_grants "
        "WHERE table_name = ANY(%s) AND grantee = 'homeagent_app' ORDER BY 1, 2",
        [tables],
    ) == [(table, privilege) for table in tables for privilege in ("INSERT", "SELECT")]
    assert run_sql(
        "SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class "
        "WHERE relname = ANY(%s) ORDER BY 1",
        [tables],
    ) == [(table, True, True) for table in tables]
    keys = {
        name
        for (name,) in run_sql(
            "SELECT conname FROM pg_constraint WHERE conrelid::regclass::text = ANY(%s)",
            [tables],
        )
    }
    assert {f"{table}_company_id_uniq" for table in tables} <= keys
    reference = ("vendor_insurance_detail", "certificate_id")
    assert (*reference, "vendor_insurance_certificate") in SAME_COMPANY_REFERENCES
    for table in tables:
        assert FENCED_TABLES[table] == ("company_id", 0)


@pytest.mark.django_db
def test_neither_company_reads_or_writes_the_others(
    two_companies: TwoCompanies,
) -> None:
    """protects=criterion 1: a company reads and writes only its own rows
    of the two tables;
    fails_when=another company's row is returned, or a row can be written
    for the other company or for its certificate;
    no_claim=two companies, each with one row of each table.
    """
    a, b = two_companies.a, two_companies.b
    ids = {}
    for company in (a, b):
        set_company(company.id)
        ids[company.id] = one_of_each(company.id)
    for company, other in ((a, b), (b, a)):
        set_company(company.id)
        for table in INSURANCE_TABLES:
            assert run_sql(f"SELECT id, company_id FROM {table}") == [
                (ids[company.id][table], company.id)
            ]
            assert (
                run_sql(
                    f"SELECT 1 FROM {table} WHERE company_id = %s OR id = %s",
                    [other.id, ids[other.id][table]],
                )
                == []
            )
        for insert, scope in (
            (insert_requirement, (other.id,)),
            (insert_detail, (other.id, other.certificate_id)),
        ):
            with (
                pytest.raises(ProgrammingError, match="row-level security"),
                transaction.atomic(),
            ):
                insert(*scope)
        with pytest.raises(IntegrityError) as error, transaction.atomic():
            insert_detail(company.id, other.certificate_id)
        assert (
            _constraint(error.value)
            == "vendor_insurance_detail_certificate_id_same_company"
        )
    set_company(None)
    for table in INSURANCE_TABLES:
        assert run_sql(f"SELECT 1 FROM {table}") == []
