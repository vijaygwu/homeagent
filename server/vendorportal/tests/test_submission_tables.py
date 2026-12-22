"""The two tables of the invoices vendors send, in the database itself
(criterion 1 of docs/specs/m3-6-a-vendor-sends-an-invoice.md), with rows
written by raw SQL, around the commands. Every test is rolled back.
"""

from typing import Any
from uuid import UUID

import pytest
from django.db import IntegrityError, ProgrammingError, transaction

from conftest import CompanyData, TwoCompanies
from inspections.tests.raw_rows import a_staff_member
from tenancy.context import set_company
from tenancy.tests.test_fence import FENCED_TABLES
from vendorportal.models import MAX_NUMBER_LENGTH, MAX_REASON_LENGTH
from vendorportal.tests.raw_rows import (
    insert,
    one_of_each,
    return_row,
    submission_row,
)
from vendorportal.tests.support import run_sql

pytestmark = pytest.mark.django_db

TABLES = ("vendor_submission", "vendor_submission_return")
CHANGES = {
    "vendor_submission": "amount_cents = 1",
    "vendor_submission_return": "reason = 'Another reason.'",
}


def _one(company: CompanyData) -> dict[str, UUID]:
    set_company(company.id)
    return one_of_each(company.id)


def _refused(table: str, row: dict[str, Any], constraint: str) -> None:
    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        insert(table, row)
        run_sql("SET CONSTRAINTS ALL IMMEDIATE")
    assert constraint in str(caught.value)


def test_both_tables_are_fenced_with_force(two_companies: TwoCompanies) -> None:
    """protects=criterion 1: a company reads and writes only its own
    submissions and returns;
    fails_when=a table is not fenced with FORCE, or one company reads, or
    writes a row for, the other;
    no_claim=the shared test of the fence covers every policy's text.
    """
    rows = {company.id: _one(company) for company in (two_companies.a, two_companies.b)}
    fenced = run_sql(
        "SELECT relname FROM pg_class WHERE relrowsecurity AND relforcerowsecurity "
        "AND relname = ANY(%s)",
        [list(TABLES)],
    )
    assert {name for (name,) in fenced} == set(TABLES)
    assert set(TABLES) <= set(FENCED_TABLES)
    for company_id, made in rows.items():
        set_company(company_id)
        for table in TABLES:
            assert run_sql(f"SELECT id FROM {table}") == [(made[table],)]
    # A's row cannot be written while B is set.
    a, b = two_companies.a, two_companies.b
    row = submission_row(a.id, rows[a.id]["vendor_portal_user"], a.vendor_id)
    set_company(b.id)
    with pytest.raises(ProgrammingError), transaction.atomic():
        insert("vendor_submission", row)


@pytest.mark.parametrize("table", TABLES)
def test_the_app_role_changes_and_deletes_nothing(
    two_companies: TwoCompanies, table: str
) -> None:
    """protects=criterion 1: the app role adds rows and no more;
    fails_when=an UPDATE, a DELETE or a TRUNCATE of either table is
    carried out;
    no_claim=the owner role is a later test's.
    """
    made = _one(two_companies.a)
    for statement in (
        f"UPDATE {table} SET {CHANGES[table]} WHERE id = %s",
        f"DELETE FROM {table} WHERE id = %s",
    ):
        with pytest.raises(ProgrammingError), transaction.atomic():
            run_sql(statement, [made[table]])
    with pytest.raises(ProgrammingError), transaction.atomic():
        run_sql(f"TRUNCATE {table} CASCADE")


def test_the_triggers_stand_for_every_role() -> None:
    """protects=criterion 1: both tables refuse an UPDATE, a DELETE and a
    TRUNCATE for every role, the owner role among them;
    fails_when=either trigger of either table is gone, is off, or runs on
    fewer of the three;
    no_claim=that the function raises is shown by the owner role's test.
    """
    found = run_sql(
        "SELECT tgrelid::regclass::text, tgname, tgtype::int, tgenabled::text "
        "FROM pg_trigger WHERE NOT tgisinternal AND tgrelid::regclass::text = ANY(%s)",
        [list(TABLES)],
    )
    expected = set()
    for table in TABLES:
        # Before each row, on delete and update; before the statement, on
        # truncate.
        expected.add((table, f"{table}_immutable", 1 + 2 + 8 + 16, "O"))
        expected.add((table, f"{table}_no_truncate", 2 + 32, "O"))
    assert set(found) == expected


@pytest.mark.django_db(databases=["default", "owner"])
def test_the_owner_role_is_refused_by_the_triggers() -> None:
    """protects=criterion 1: append-only for the owner role too;
    fails_when=the owner role updates, deletes or truncates a row;
    no_claim=the company is made here by raw SQL and rolled back.
    """
    company = UUID("01960000-0000-7000-8000-0000000000e6")
    run_sql("SELECT set_config('app.company_id', %s, true)", [str(company)], "owner")
    insert("company", {"id": company, "name": "Owner role submissions"}, "owner")
    made = one_of_each(company, using="owner")
    # A table with a foreign-key check still to come is not truncated at all.
    run_sql("SET CONSTRAINTS ALL IMMEDIATE", using="owner")
    for table in TABLES:
        for statement in (
            f"UPDATE {table} SET {CHANGES[table]} WHERE id = '{made[table]}'",
            f"DELETE FROM {table} WHERE id = '{made[table]}'",
            f"TRUNCATE {', '.join(TABLES)}",
        ):
            with (
                pytest.raises(ProgrammingError, match="is append-only"),
                transaction.atomic(using="owner"),
            ):
                run_sql(statement, using="owner")


def test_a_submission_is_returned_once(two_companies: TwoCompanies) -> None:
    """protects=criterion 1: the database itself refuses a second return;
    fails_when=a second row for one submission is stored;
    no_claim=the command's own refusal is test_return.py's.
    """
    company = two_companies.a
    made = _one(company)
    _refused(
        "vendor_submission_return",
        return_row(company.id, made["vendor_submission"], a_staff_member(company.id)),
        "submission",
    )


@pytest.mark.parametrize(
    ("columns", "constraint"),
    [
        ({"other_association": None}, "one_association"),
        ({"association_id": "own"}, "one_association"),
        ({"other_association": ""}, "other_association"),
        ({"other_association": "a" * 201}, "other_association"),
        ({"invoice_number": ""}, "invoice_number"),
        ({"invoice_number": "1" * (MAX_NUMBER_LENGTH + 1)}, "invoice_number"),
        ({"description": ""}, "description"),
        ({"description": "a" * 201}, "description"),
        ({"amount_cents": 0}, "amount_cents"),
        ({"amount_cents": 10**12 + 1}, "amount_cents"),
    ],
)
def test_a_submission_outside_its_limits_is_refused(
    two_companies: TwoCompanies, columns: dict[str, Any], constraint: str
) -> None:
    """protects=criterion 1: exactly one of an association and a typed
    name, and each value inside the ledger's limits;
    fails_when=a row with both, with neither, or with a value outside is
    stored, or another check refuses it;
    no_claim=the values at the limits are the next test's.
    """
    company = two_companies.a
    login = _one(company)["vendor_portal_user"]
    if columns.get("association_id") == "own":
        columns = {"association_id": company.association_ids[0]}
    _refused(
        "vendor_submission",
        submission_row(company.id, login, company.vendor_id, **columns),
        f"vendor_submission_{constraint}_check",
    )


def test_the_values_at_the_limits_are_stored(two_companies: TwoCompanies) -> None:
    """protects=criterion 1: the limits are the ledger's and no tighter;
    fails_when=the longest number, name, description or reason, or the
    largest or smallest amount, is refused;
    no_claim=a reason past its length is refused here too.
    """
    company = two_companies.a
    login = _one(company)["vendor_portal_user"]
    staff = a_staff_member(company.id)
    for columns in (
        {
            "other_association": "a" * 200,
            "invoice_number": "1" * MAX_NUMBER_LENGTH,
            "description": "d" * 200,
            "amount_cents": 10**12,
        },
        {
            "other_association": None,
            "association_id": company.association_ids[0],
            "amount_cents": 1,
        },
    ):
        kept = insert(
            "vendor_submission",
            submission_row(company.id, login, company.vendor_id, **columns),
        )
    for reason in ("", "r" * (MAX_REASON_LENGTH + 1)):
        _refused(
            "vendor_submission_return",
            return_row(company.id, kept, staff, reason=reason),
            "vendor_submission_return_reason_check",
        )
    insert(
        "vendor_submission_return",
        return_row(company.id, kept, staff, reason="r" * MAX_REASON_LENGTH),
    )


def test_a_row_names_rows_of_its_own_company(two_companies: TwoCompanies) -> None:
    """protects=criterion 1 and ledger rule 8: each reference is held
    together with the company;
    fails_when=a submission names another company's login, vendor or
    association, or a return another company's submission or staff member;
    no_claim=the shared test of the fence covers how each key is written.
    """
    a, b = two_companies.a, two_companies.b
    theirs = _one(b)
    their_staff = a_staff_member(b.id)
    ours = _one(a)
    staff = a_staff_member(a.id)
    login = ours["vendor_portal_user"]
    for row in (
        submission_row(a.id, theirs["vendor_portal_user"], a.vendor_id),
        submission_row(a.id, login, b.vendor_id),
        submission_row(
            a.id,
            login,
            a.vendor_id,
            other_association=None,
            association_id=b.association_ids[0],
        ),
    ):
        _refused("vendor_submission", row, "violates foreign key constraint")
    fresh = insert("vendor_submission", submission_row(a.id, login, a.vendor_id))
    for row in (
        return_row(a.id, theirs["vendor_submission"], staff),
        return_row(a.id, fresh, their_staff),
    ):
        _refused("vendor_submission_return", row, "violates foreign key constraint")
