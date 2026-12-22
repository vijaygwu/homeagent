"""The three tables of the vendors' records in the database itself (V2-9,
V2-10): they are append-only for every role, they are fenced, a row names a
vendor of its own company, and their columns keep a row well formed.
Checked with rows written by raw SQL, around the commands.
"""

import re
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import DataError, IntegrityError, ProgrammingError, transaction

from actions.tests.world import World
from conftest import ApiClient, TwoCompanies, run_command, staff_actor
from tenancy.context import set_company
from tenancy.tests.test_fence import FENCED_TABLES, SAME_COMPANY_REFERENCES
from vendors import settings
from vendors.models import (
    INSURANCE_KINDS,
    VendorInsuranceCertificate,
    VendorLicense,
    VendorTaxForm,
)
from vendors.tests.support import (
    COMMANDS,
    INSERTS,
    PAYLOADS,
    VENDOR_RECORD_TABLES,
    insert_certificate,
    insert_license,
    insert_tax_form,
    new_vendor,
    record_rows,
    run_sql,
)

MODELS = (VendorTaxForm, VendorInsuranceCertificate, VendorLicense)
# Rows the owner-role test makes for itself: the owner alias cannot see what
# the default connection has not committed.
OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000e2")
# The day asked about in the fence's readings.
ON = "2026-12-15"


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def _current_user(using: str = "default") -> str:
    ((user,),) = run_sql("SELECT current_user", using=using)
    return str(user)


def _refused(constraint: str, insert: Any, *arguments: Any, **columns: Any) -> None:
    """The insert is refused by the constraint with that name, and leaves
    the transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert(*arguments, **columns)
    assert _constraint(error.value) == constraint, (constraint, arguments, columns)


# --- Append-only, and rows outside the rules -----------------------------------


@pytest.mark.django_db
def test_the_tables_refuse_changes(world: World) -> None:
    """protects=a recorded tax form, certificate or license cannot be
    changed or removed through the database by the app;
    fails_when=an update, a delete or a truncate of one of the three tables
    is accepted for the app role;
    no_claim=the owner role is in the two tests after the next.
    """
    assert _current_user() == "homeagent_app"
    stored = record_rows()
    # The fixture's tax form, certificate and license: one row each.
    assert [len(rows) for rows in stored.values()] == [1, 1, 1]
    attempts = [
        "UPDATE vendor_tax_form SET received_on = '2021-01-01'",
        "UPDATE vendor_tax_form SET tax_classification = 'other'",
        "UPDATE vendor_tax_form SET created_at = now()",
        "DELETE FROM vendor_tax_form",
        "TRUNCATE vendor_tax_form",
        "UPDATE vendor_insurance_certificate SET expires_on = '2099-01-01'",
        "UPDATE vendor_insurance_certificate SET carrier = 'Another carrier'",
        "DELETE FROM vendor_insurance_certificate",
        "DELETE FROM vendor_insurance_certificate WHERE kind = 'general_liability'",
        "TRUNCATE vendor_insurance_certificate, vendor_insurance_detail",
        "UPDATE vendor_license SET expires_on = '2099-01-01'",
        "UPDATE vendor_license SET license_number = 'DEMO-LIC-999999'",
        "DELETE FROM vendor_license",
        "TRUNCATE vendor_license",
        (
            "TRUNCATE vendor_tax_form, vendor_insurance_certificate, "
            "vendor_insurance_detail, vendor_license"
        ),
        "TRUNCATE vendor_license CASCADE",
    ]
    for sql in attempts:
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            run_sql(sql)
    for model in MODELS:
        with pytest.raises(ProgrammingError), transaction.atomic():
            model._default_manager.update(vendor_id=uuid4())
        # No certificate here has a detail, and nothing else references a
        # record, so the ORM gets as far as the database.
        with pytest.raises(ProgrammingError), transaction.atomic():
            model._default_manager.all().delete()
    assert record_rows() == stored


@pytest.mark.django_db
def test_a_row_keeps_the_rules(world: World, two_companies: TwoCompanies) -> None:
    """protects=a row of the three tables is well formed whoever writes it;
    fails_when=the database accepts a classification outside the seven, a
    kind outside the two, an empty or overlong carrier or issuer, a number
    outside the pattern, an actor outside the three or one that does not
    match its id, or a vendor of another company;
    no_claim=each insert differs from one that is accepted in the one
    thing that is wrong.
    """
    company_id = world.company.id
    vendor_id = new_vendor(world.admin)
    scope = (company_id, vendor_id)
    staff = world.staff_ids["admin"]

    # A classification outside the seven, and each of the seven.
    for value in ("llc", "Individual", "", "sole_proprietor"):
        _refused(
            "vendor_tax_form_classification_check",
            insert_tax_form,
            *scope,
            tax_classification=value,
        )
    for value in settings.TAX_CLASSIFICATIONS:
        insert_tax_form(*scope, tax_classification=value)
    assert len(settings.TAX_CLASSIFICATIONS) == 7
    # A kind outside the two.
    for value in ("umbrella", "General_liability", ""):
        _refused(
            "vendor_insurance_certificate_kind_check",
            insert_certificate,
            *scope,
            kind=value,
        )
    for value in INSURANCE_KINDS:
        insert_certificate(*scope, kind=value)
    # A carrier and an issuer are 1 to 200 characters.
    for value in ("", "c" * 201):
        _refused(
            "vendor_insurance_certificate_carrier_check",
            insert_certificate,
            *scope,
            carrier=value,
        )
        _refused(
            "vendor_license_issued_by_check", insert_license, *scope, issued_by=value
        )
    for value in ("c", "c" * 200):
        insert_certificate(*scope, carrier=value)
        insert_license(*scope, issued_by=value)
    # A policy number and a license number are 1 to 40 characters: ASCII
    # letters and digits, and after the first also a space, a dot, a slash
    # and a hyphen.
    for value in (
        "",
        "D" * 41,
        "-DEMO-GL-000001",
        " DEMO",
        ".DEMO",
        "/DEMO",
        "DEMO_GL_000001",
        "DEMO-GL-00000é",
        "ÉDEMO",
        "DEMO－GL",
        "DEMO-GL#1",
        "DEMO\nGL",
        "DEMO-GL-000001\n",
    ):
        _refused(
            "vendor_insurance_certificate_policy_number_check",
            insert_certificate,
            *scope,
            policy_number=value,
        )
        _refused(
            "vendor_license_license_number_check",
            insert_license,
            *scope,
            license_number=value,
        )
    for value in ("D", "D" * 40, "9", "A 1./-z", "DEMO-GL-000001", "demo/gl.1 2"):
        insert_certificate(*scope, policy_number=value)
        insert_license(*scope, license_number=value)
    # The actor is one of the three, and its id is null exactly when the
    # actor is the system.
    for table, insert in INSERTS.items():
        _refused(f"{table}_recorded_by_id_check", insert, *scope, recorded_by_id=staff)
        _refused(
            f"{table}_recorded_by_id_check", insert, *scope, recorded_by_type="staff"
        )
        _refused(
            f"{table}_recorded_by_id_check", insert, *scope, recorded_by_type="agent"
        )
        _refused(
            f"{table}_recorded_by_type_check",
            insert,
            *scope,
            recorded_by_type="owner",
            recorded_by_id=staff,
        )
        insert(*scope, recorded_by_type="staff", recorded_by_id=staff)
        insert(*scope, recorded_by_type="agent", recorded_by_id=world.agent.id)
        # A vendor of another company, and one that does not exist.
        _refused(
            f"{table}_vendor_id_same_company",
            insert,
            company_id,
            two_companies.b.vendor_id,
        )
        with pytest.raises(IntegrityError), transaction.atomic():
            insert(company_id, uuid4())
        # A day is a day.
        column = "received_on" if table == "vendor_tax_form" else "expires_on"
        with pytest.raises(DataError), transaction.atomic():
            insert(*scope, **{column: "2026-02-31"})
        with pytest.raises(IntegrityError), transaction.atomic():
            insert(*scope, **{column: None})
    # The database's checks hold the lists the settings and the model hold.
    checks = dict(
        run_sql(
            "SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint "
            "WHERE conname = ANY(%s)",
            [
                [
                    "vendor_tax_form_classification_check",
                    "vendor_insurance_certificate_kind_check",
                ]
            ],
        )
    )
    quoted = re.compile(r"'([a-z_]+)'")
    assert sorted(quoted.findall(checks["vendor_tax_form_classification_check"])) == (
        sorted(settings.TAX_CLASSIFICATIONS)
    )
    assert sorted(
        quoted.findall(checks["vendor_insurance_certificate_kind_check"])
    ) == sorted(INSURANCE_KINDS)


def _owner_records() -> dict[str, UUID]:
    """A company with one vendor that has one row of each table, written
    through the owner alias. Returns the id of the row in each table."""
    set_company(OWNER_COMPANY, using="owner")
    run_sql(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Records Management')",
        [OWNER_COMPANY],
        using="owner",
    )
    ((vendor_id,),) = run_sql(
        "INSERT INTO vendor (company_id, name, trade) "
        "VALUES (%s, 'Owner Records Plumbing', 'plumbing') RETURNING id",
        [OWNER_COMPANY],
        using="owner",
    )
    return {
        table: insert(OWNER_COMPANY, vendor_id, using="owner")
        for table, insert in INSERTS.items()
    }


@pytest.mark.django_db(databases=["default", "owner"])
def test_rows_cannot_be_changed_by_the_owner_role() -> None:
    """protects=a record cannot be changed or deleted even by the role that
    holds every privilege;
    fails_when=a table lacks the trigger that refuses an update or a
    delete, so that the owner role's statement is carried out;
    no_claim=the owner role can still drop a trigger.
    """
    row_ids = _owner_records()
    assert _current_user("owner") == "homeagent_owner"
    assert tuple(row_ids) == VENDOR_RECORD_TABLES
    stored = record_rows("owner")
    assert all(len(rows) == 1 for rows in stored.values())
    for table, row_id in row_ids.items():
        for sql in (
            f"UPDATE {table} SET created_at = now() WHERE id = %s",
            f"UPDATE {table} SET vendor_id = vendor_id WHERE id = %s",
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
        "UPDATE vendor_tax_form SET tax_classification = 'other'",
        "UPDATE vendor_insurance_certificate SET expires_on = '2099-01-01'",
        "UPDATE vendor_license SET expires_on = '2099-01-01'",
    ):
        with (
            pytest.raises(ProgrammingError, match="is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")
    assert record_rows("owner") == stored


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_truncate_the_tables() -> None:
    """protects=the three tables cannot be emptied, even by the role that
    holds every privilege;
    fails_when=a `TRUNCATE` of one of them, alone, with others or with
    `CASCADE`, is carried out for the owner role, or is refused by
    anything but the table's own trigger;
    no_claim=the owner role can still drop a trigger.
    """
    # No fixture and no insert in this test: a TRUNCATE in the transaction
    # of an insert fails earlier, on pending trigger events. A certificate's
    # table is named with the one that references it, for the same reason.
    assert _current_user("owner") == "homeagent_owner"
    for sql, table in (
        ("TRUNCATE vendor_tax_form", "vendor_tax_form"),
        ("TRUNCATE vendor_tax_form CASCADE", "vendor_tax_form"),
        (
            "TRUNCATE vendor_insurance_certificate, vendor_insurance_detail",
            "vendor_insurance_certificate",
        ),
        (
            "TRUNCATE vendor_insurance_certificate CASCADE",
            "vendor_insurance_certificate",
        ),
        ("TRUNCATE vendor_license", "vendor_license"),
        ("TRUNCATE vendor_license CASCADE", "vendor_license"),
        (
            (
                "TRUNCATE vendor_tax_form, vendor_insurance_certificate, "
                "vendor_insurance_detail, vendor_license"
            ),
            "vendor_tax_form",
        ),
        ("TRUNCATE vendor_license, vendor_tax_form CASCADE", "vendor_license"),
    ):
        with (
            pytest.raises(ProgrammingError, match=f"{table} is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")


@pytest.mark.django_db
def test_triggers_and_privileges_exist() -> None:
    """protects=each of the three tables has what the migration gives it:
    its two append-only triggers, the app role's SELECT and INSERT and
    nothing else, the fence, forced, its key and its same-company
    reference to the vendor, and no index beyond those of its keys and its
    two references;
    fails_when=a trigger, a grant, the fence or its forcing, a key or a
    reference is missing or is another, or an index or a unique constraint
    was added;
    no_claim=the catalog is read; what each of them refuses is held by the
    other tests of this file.
    """
    tables = list(VENDOR_RECORD_TABLES)
    triggers = run_sql(
        "SELECT tgrelid::regclass::text, tgname, tgenabled, p.proname "
        "FROM pg_trigger t JOIN pg_proc p ON p.oid = t.tgfoid "
        "WHERE tgrelid::regclass::text = ANY(%s) AND NOT tgisinternal "
        "ORDER BY 1, 2",
        [tables],
    )
    assert triggers == [
        (table, f"{table}_{suffix}", "O", "vendor_record_append_only")
        for table in sorted(tables)
        for suffix in ("immutable", "no_truncate")
    ]
    grants: dict[str, list[str]] = {table: [] for table in tables}
    for table, privilege in run_sql(
        "SELECT table_name, privilege_type FROM information_schema.role_table_grants "
        "WHERE table_name = ANY(%s) AND grantee = 'homeagent_app' ORDER BY 1, 2",
        [tables],
    ):
        grants[table].append(privilege)
    assert grants == {table: ["INSERT", "SELECT"] for table in tables}
    flags = run_sql(
        "SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class "
        "WHERE relname = ANY(%s) ORDER BY 1",
        [tables],
    )
    assert flags == [(table, True, True) for table in sorted(tables)]
    policies = run_sql(
        "SELECT tablename, policyname FROM pg_policies WHERE tablename = ANY(%s) "
        "ORDER BY 1",
        [tables],
    )
    assert policies == [(table, "tenant_isolation") for table in sorted(tables)]
    constraints = {
        row[0]
        for row in run_sql(
            "SELECT conname FROM pg_constraint "
            "WHERE conrelid::regclass::text = ANY(%s)",
            [tables],
        )
    }
    for table in tables:
        assert f"{table}_company_id_uniq" in constraints
        assert f"{table}_vendor_id_same_company" in constraints
        assert f"{table}_recorded_by_id_check" in constraints
        assert f"{table}_recorded_by_type_check" in constraints
    # The fence test knows the three tables and their three references.
    for table in tables:
        assert FENCED_TABLES[table] == ("company_id", 1)
        assert (table, "vendor_id", "vendor") in SAME_COMPANY_REFERENCES
    # No unique constraint beyond the keys, and no index beyond the keys'
    # and the one Django gives each reference.
    indexes = run_sql(
        "SELECT tablename, count(*) FROM pg_indexes WHERE tablename = ANY(%s) "
        "GROUP BY 1 ORDER BY 1",
        [tables],
    )
    assert indexes == [(table, 4) for table in sorted(tables)]


# --- The fence ----------------------------------------------------------------


@pytest.mark.django_db
def test_the_tables_are_fenced(
    two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """protects=a company reads and writes only its own vendors' records,
    by raw SQL, through the three readings and through the three commands;
    fails_when=another company's row is returned anywhere, a row can be
    written for the other company or can name its vendor, or a command
    that names the other company's vendor is carried out;
    no_claim=two companies from the fixture, each with one row of each
    table.
    """
    a, b = two_companies.a, two_companies.b
    ids = {
        company.id: {
            "vendor_tax_form": company.tax_form_id,
            "vendor_insurance_certificate": company.certificate_id,
            "vendor_license": company.license_id,
        }
        for company in (a, b)
    }
    for company, other in ((a, b), (b, a)):
        # By raw SQL: its own row of each table, and nothing of the other
        # company's, also when asked for by id or by vendor.
        set_company(company.id)
        own = record_rows()
        assert {table: [row[0] for row in rows] for table, rows in own.items()} == {
            table: [row_id] for table, row_id in ids[company.id].items()
        }
        for table in VENDOR_RECORD_TABLES:
            assert run_sql(f"SELECT DISTINCT company_id FROM {table}") == [
                (company.id,)
            ]
            for column, value in (
                ("company_id", other.id),
                ("id", ids[other.id][table]),
                ("vendor_id", other.vendor_id),
            ):
                assert (
                    run_sql(f"SELECT 1 FROM {table} WHERE {column} = %s", [value]) == []
                ), (table, column)
        for table, insert in INSERTS.items():
            # A row of the other company cannot be written from here, and a
            # row of this company cannot name the other's vendor.
            with (
                pytest.raises(ProgrammingError, match="row-level security"),
                transaction.atomic(),
            ):
                insert(other.id, other.vendor_id)
            _refused(
                f"{table}_vendor_id_same_company", insert, company.id, other.vendor_id
            )
        # A command that names the other company's vendor ends `not_found`
        # and changes no row of either.
        admin = staff_actor(company.admin_id)
        for command in COMMANDS:
            outcome = run_command(command, PAYLOADS[command](other.vendor_id), admin)
            assert (outcome.outcome, outcome.error_code) == (
                "rejected_invalid",
                "not_found",
            ), (command, outcome)
        assert record_rows() == own
        set_company(other.id)
        assert {
            table: len(rows) for table, rows in record_rows().items()
        } == dict.fromkeys(VENDOR_RECORD_TABLES, 1)

    set_company(None)
    for table in VENDOR_RECORD_TABLES:
        assert run_sql(f"SELECT 1 FROM {table}") == []

    # Through the three readings: each company's admin reads its own
    # vendor's records and standing, and nothing of the other's.
    for company, other in ((a, b), (b, a)):
        client = ApiClient()
        assert client.login(company.admin_email).status_code == 200
        listed = client.get("/api/vendors", {"on": ON})
        assert listed.status_code == 200
        assert [(item["id"], item["standing"]) for item in listed.json()["items"]] == [
            (str(company.vendor_id), {"state": "insurance_expired", "soon_days": 30})
        ]
        needing = client.get("/api/vendors", {"on": ON, "attention": "true"})
        assert [item["id"] for item in needing.json()["items"]] == [
            str(company.vendor_id)
        ]
        read = client.get(f"/api/vendors/{company.vendor_id}", {"on": ON})
        assert read.status_code == 200
        body = read.json()
        assert [row["id"] for row in body["tax_forms"]] == [str(company.tax_form_id)]
        assert [row["id"] for row in body["insurance"]] == [str(company.certificate_id)]
        assert [row["id"] for row in body["licenses"]] == [str(company.license_id)]
        assert body["standing"]["state"] == "insurance_expired"
        bills = client.get(
            f"/api/associations/{company.association_ids[0]}/bills", {"on": ON}
        )
        assert bills.status_code == 200
        assert [item["vendor"] for item in bills.json()["items"]] == [
            {
                "id": str(company.vendor_id),
                "name": body["name"],
                "standing": {"state": "insurance_expired", "soon_days": 30},
            }
        ]
        for path in (
            f"/api/vendors/{other.vendor_id}",
            f"/api/associations/{other.association_ids[0]}/bills",
        ):
            answer = client.get(path, {"on": ON})
            assert answer.status_code == 404, path
            assert answer.json() == {"detail": "not found"}
