"""The three tables of an association's rule sheet, in the database itself
(criterion 8 of docs/specs/m5-1-association-onboarding.md), with rows written
by raw SQL, around the commands. Every test is rolled back.
"""

from typing import Any
from uuid import UUID

import psycopg
import pytest
from django.db import DatabaseError, IntegrityError, ProgrammingError, transaction

from assistant.tests.raw_rows import an_agent
from conftest import CompanyData, TwoCompanies
from correspondence.tests.raw_rows import insert
from correspondence.tests.support import run_sql
from inspections.tests.raw_rows import a_staff_member
from onboarding.tests.raw_rows import (
    SHEET_TABLES,
    association_rule_row,
    one_of_each,
    sheet_reading_row,
    sheet_request_row,
)
from tenancy.context import set_company
from tenancy.tests.test_fence import FENCED_TABLES

pytestmark = pytest.mark.django_db

CHANGES = {
    "sheet_request": "model = 'another'",
    "sheet_reading": "model = 'another'",
    "association_rule": "number = 1",
}


def _one(company: CompanyData) -> dict[str, UUID]:
    set_company(company.id)
    return one_of_each(company.id, company.association_ids[0], company.document_id)


def _refused(table: str, row: dict[str, Any], constraint: str) -> None:
    """The database refuses the row, by this constraint and no other."""
    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        insert(table, row)
        run_sql("SET CONSTRAINTS ALL IMMEDIATE")
    cause = caught.value.__cause__
    assert isinstance(cause, psycopg.Error)
    assert cause.diag.constraint_name == constraint, row


def test_the_tables_are_fenced_with_force(two_companies: TwoCompanies) -> None:
    """protects=criterion 8: a company reads and writes only its own
    requests, readings and rules;
    fails_when=a table is not fenced with FORCE, or one company reads, or
    writes a row for, the other;
    no_claim=the shared test of the fence covers every policy's text.
    """
    rows = {company.id: _one(company) for company in (two_companies.a, two_companies.b)}
    fenced = run_sql(
        "SELECT relname FROM pg_class WHERE relrowsecurity AND relforcerowsecurity "
        "AND relname = ANY(%s)",
        [list(SHEET_TABLES)],
    )
    assert {name for (name,) in fenced} == set(SHEET_TABLES)
    assert set(SHEET_TABLES) <= set(FENCED_TABLES)
    for company_id, made in rows.items():
        set_company(company_id)
        for table in SHEET_TABLES:
            assert run_sql(f"SELECT id FROM {table}") == [(made[table],)]
    # A's rows cannot be written while B is set.
    a = two_companies.a
    set_company(a.id)
    association, staff = a.association_ids[0], a_staff_member(a.id)
    request = insert(
        "sheet_request", sheet_request_row(a.id, association, staff, [a.document_id])
    )
    agent = an_agent(a.id)
    set_company(two_companies.b.id)
    for table, row in (
        ("sheet_request", sheet_request_row(a.id, association, staff, [a.document_id])),
        ("sheet_reading", sheet_reading_row(a.id, request, association, agent)),
        ("association_rule", association_rule_row(a.id, association, staff)),
    ):
        with pytest.raises(ProgrammingError), transaction.atomic():
            insert(table, row)


@pytest.mark.parametrize("table", SHEET_TABLES)
def test_the_app_role_changes_and_deletes_nothing(
    two_companies: TwoCompanies, table: str
) -> None:
    """protects=criterion 8: the app role adds rows and no more;
    fails_when=an UPDATE, a DELETE or a TRUNCATE of a table is carried out;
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
    """protects=criterion 8: the tables refuse an UPDATE, a DELETE and a
    TRUNCATE for every role, the owner role among them;
    fails_when=either trigger of a table is gone, is off, or runs on fewer
    of the three;
    no_claim=that the function raises is shown by the owner role's test.
    """
    found = run_sql(
        "SELECT tgrelid::regclass::text, tgname, tgtype::int, tgenabled::text "
        "FROM pg_trigger WHERE NOT tgisinternal AND tgrelid::regclass::text = ANY(%s)",
        [list(SHEET_TABLES)],
    )
    expected = set()
    for table in SHEET_TABLES:
        # Before each row, on delete and update; before the statement, on
        # truncate.
        expected.add((table, f"{table}_immutable", 1 + 2 + 8 + 16, "O"))
        expected.add((table, f"{table}_no_truncate", 2 + 32, "O"))
    assert set(found) == expected


@pytest.mark.django_db(databases=["default", "owner"])
def test_the_owner_role_is_refused_by_the_triggers() -> None:
    """protects=criterion 8: append-only for the owner role too;
    fails_when=the owner role updates, deletes or truncates a row;
    no_claim=the company is made here by raw SQL and rolled back.
    """
    company = UUID("01960000-0000-7000-8000-0000000000e8")
    run_sql("SELECT set_config('app.company_id', %s, true)", [str(company)], "owner")
    insert("company", {"id": company, "name": "Owner role sheets"}, "owner")
    association = insert(
        "association",
        {"company_id": company, "name": "Raw", "kind": "hoa", "state": "TX"},
        "owner",
    )
    document = insert(
        "document",
        {
            "company_id": company,
            "association_id": association,
            "kind": "rules",
            "title": "Raw rules",
            "effective_date": "2020-01-01",
            "recorded_by_type": "system",
        },
        "owner",
    )
    made = one_of_each(company, association, document, "owner")
    # A table with a foreign-key check still to come is not truncated at all.
    run_sql("SET CONSTRAINTS ALL IMMEDIATE", using="owner")
    for table in SHEET_TABLES:
        for statement in (
            f"UPDATE {table} SET {CHANGES[table]} WHERE id = '{made[table]}'",
            f"DELETE FROM {table} WHERE id = '{made[table]}'",
            f"TRUNCATE {', '.join(SHEET_TABLES)}",
        ):
            with (
                pytest.raises(DatabaseError, match="is append-only"),
                transaction.atomic(using="owner"),
            ):
                run_sql(statement, using="owner")


def test_a_row_names_rows_of_its_own_association(two_companies: TwoCompanies) -> None:
    """protects=criterion 8: a reading is of its request's association, and
    a rule's document and reading are of the rule's; a request is read once;
    fails_when=a row that names one of another association of the same
    company, or a second reading of a request, is stored;
    no_claim=a row of another company is the shared test's of the fence.
    """
    company = two_companies.a
    made = _one(company)
    own, other = company.association_ids
    staff, agent = a_staff_member(company.id), an_agent(company.id)
    _refused(
        "sheet_reading",
        sheet_reading_row(company.id, made["sheet_request"], own, agent),
        "sheet_reading_request_uniq",
    )
    request = insert(
        "sheet_request",
        sheet_request_row(company.id, own, staff, [company.document_id]),
    )
    _refused(
        "sheet_reading",
        sheet_reading_row(company.id, request, other, agent),
        "sheet_reading_request_id_same_association",
    )
    source = {
        "document_id": company.document_id,
        "section_number": "1",
        "quotation": "A sentence.",
    }
    _refused(
        "association_rule",
        association_rule_row(company.id, other, staff, **source),
        "association_rule_document_id_same_association",
    )
    # A document of its own, so that the reading alone is another's.
    theirs = insert(
        "document",
        {
            "company_id": company.id,
            "association_id": other,
            "kind": "rules",
            "title": "Rules of the other",
            "effective_date": "2020-01-01",
            "recorded_by_type": "system",
        },
    )
    _refused(
        "association_rule",
        association_rule_row(
            company.id,
            other,
            staff,
            **(source | {"document_id": theirs}),
            reading_id=made["sheet_reading"],
        ),
        "association_rule_reading_id_same_association",
    )


def test_what_a_reading_holds_goes_with_its_outcome(
    two_companies: TwoCompanies,
) -> None:
    """protects="The tables": a request that was not read holds nothing
    found, and documents were read exactly where the reply was usable;
    fails_when=a row outside these is stored, or one inside them is not;
    no_claim=the entries' own shape is held by the command.
    """
    company = two_companies.a
    set_company(company.id)
    association = company.association_ids[0]
    staff, agent = a_staff_member(company.id), an_agent(company.id)

    def row(**columns: Any) -> dict[str, Any]:
        request = insert(
            "sheet_request",
            sheet_request_row(company.id, association, staff, [company.document_id]),
        )
        return sheet_reading_row(company.id, request, association, agent, **columns)

    not_read = {"outcome": "needs_person", "disposition": "level_off"}
    insert("sheet_reading", row(**not_read))
    for columns, constraint in (
        ({"disposition": "level_off"}, "sheet_reading_usable_check"),
        ({"outcome": "needs_person"}, "sheet_reading_usable_check"),
        ({**not_read, "stood": '[{"a": 1}]'}, "sheet_reading_nothing_read_check"),
        ({**not_read, "proposals": '{"a": "b"}'}, "sheet_reading_nothing_read_check"),
        ({"stood": "{}"}, "sheet_reading_lists_check"),
        ({"other": f"[{','.join(['1'] * 101)}]"}, "sheet_reading_lists_check"),
        ({**not_read, "outcome": "answered"}, "sheet_reading_outcome_check"),
        ({**not_read, "disposition": "lost"}, "sheet_reading_disposition_check"),
        ({"input_tokens": -1}, "sheet_reading_counts_check"),
        ({"model": ""}, "sheet_reading_names_check"),
    ):
        # Each of these rows breaks one check alone.
        _refused("sheet_reading", row(**columns), constraint)
    _refused(
        "sheet_request",
        sheet_request_row(company.id, association, staff, []),
        "sheet_request_documents_check",
    )


def test_a_rule_holds_one_value_of_its_kind(two_companies: TwoCompanies) -> None:
    """protects="The tables": a rule holds a number, a choice or a text by
    its kind, and none where no rule is set, and its sentence with where it
    stands, or neither; what a reading gave has a sentence and is no
    person's text;
    fails_when=a row outside these is stored, or one inside them is not;
    no_claim=which kinds a rule may have is held by the command.
    """
    company = two_companies.a
    made = _one(company)
    association, staff = company.association_ids[0], a_staff_member(company.id)
    source = {
        "document_id": company.document_id,
        "section_number": "1",
        "quotation": "A sentence.",
    }
    read = {**source, "reading_id": made["sheet_reading"]}

    def row(**columns: Any) -> dict[str, Any]:
        return association_rule_row(company.id, association, staff, **columns)

    choice = {"kind": "choice", "number": None, "choice": "monthly"}
    text = {"kind": "text", "number": None, "text": "Ask the board."}
    none = {"kind": "no_rule", "number": None}
    stored: list[dict[str, Any]] = [
        {},
        source,
        read,
        choice,
        text,
        none,
        {**none, **read},
    ]
    for columns in stored:
        insert("association_rule", row(**columns))
    outside: list[tuple[dict[str, Any], str]] = [
        ({"number": None}, "association_rule_value_check"),
        ({"number": -1}, "association_rule_value_check"),
        ({"choice": "monthly"}, "association_rule_value_check"),
        ({**choice, "number": 1}, "association_rule_value_check"),
        ({**choice, "choice": None}, "association_rule_value_check"),
        ({**text, "text": ""}, "association_rule_value_check"),
        ({**none, "text": "None."}, "association_rule_value_check"),
        ({**source, "quotation": None}, "association_rule_source_check"),
        ({**source, "section_number": None}, "association_rule_source_check"),
        ({"reading_id": made["sheet_reading"]}, "association_rule_read_check"),
        ({**text, **read}, "association_rule_read_check"),
        ({"rule": ""}, "association_rule_rule_check"),
    ]
    for columns, constraint in outside:
        _refused("association_rule", row(**columns), constraint)
    _refused("association_rule", row(kind="other"), "association_rule_kind_check")
