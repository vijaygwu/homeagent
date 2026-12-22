"""The five tables of owners' questions in the database itself (criterion 1
of docs/specs/m4-3-homeowner-assistant.md), with rows written by raw SQL, around the commands. Every test is rolled back.
"""

from typing import Any
from uuid import UUID

import pytest
from django.db import (
    IntegrityError,
    ProgrammingError,
    transaction,
)

from assistant.models import (
    HANDLING_KINDS,
    MAX_QUESTION_LENGTH,
    MAX_REPLY_LENGTH,
    OwnerQuestion,
    OwnerQuestionHandling,
)
from assistant.tests.raw_rows import (
    ASSISTANT_TABLES,
    a_login,
    handling_row,
    one_of_each,
    question_row,
)
from conftest import CompanyData, TwoCompanies
from correspondence.tests.raw_rows import insert
from correspondence.tests.support import run_sql
from tenancy.context import set_company
from tenancy.tests.test_fence import FENCED_TABLES, SAME_COMPANY_REFERENCES

pytestmark = pytest.mark.django_db

CHANGES = {
    "owner_question": "text = 'Other words.'",
    "owner_question_handling": "reply = 'Another reply.'",
    "assistant_answer": "as_of = '2025-03-12'",
    "assistant_reading": "disposition = 'refused'",
    "person_asked": "created_at = now()",
}


def _one(company: CompanyData) -> dict[str, UUID]:
    set_company(company.id)
    return one_of_each(company.id, company.association_ids[0], company.unit_ids[0])


def _refused(table: str, row: dict[str, Any], constraint: str) -> None:
    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        insert(table, row)
    assert constraint in str(caught.value)


def test_the_five_tables_are_fenced_with_force(two_companies: TwoCompanies) -> None:
    """protects=criterion 1: a company reads and writes only its own
    questions and what stands beside them;
    fails_when=a table is not fenced with FORCE, or one company reads,
    or writes a row for, the other;
    no_claim=the shared test of the fence covers every policy's text.
    """
    rows = {company.id: _one(company) for company in (two_companies.a, two_companies.b)}
    fenced = run_sql(
        "SELECT relname FROM pg_class WHERE relrowsecurity AND relforcerowsecurity "
        "AND relname = ANY(%s)",
        [list(ASSISTANT_TABLES)],
    )
    assert {name for (name,) in fenced} == set(ASSISTANT_TABLES)
    assert set(ASSISTANT_TABLES) <= set(FENCED_TABLES)
    for company_id, made in rows.items():
        set_company(company_id)
        for table, row_id in made.items():
            assert run_sql(f"SELECT id FROM {table}") == [(row_id,)]
    # A's row cannot be written while B is set.
    a, b = two_companies.a, two_companies.b
    set_company(a.id)
    row = question_row(a.id, a_login(a.id), a.association_ids[0], a.unit_ids[0])
    set_company(b.id)
    with pytest.raises(ProgrammingError), transaction.atomic():
        insert("owner_question", row)


@pytest.mark.parametrize("table", ASSISTANT_TABLES)
def test_the_app_role_changes_and_deletes_nothing(
    two_companies: TwoCompanies, table: str
) -> None:
    """protects=criterion 1: the app role adds rows and no more;
    fails_when=an UPDATE, a DELETE or a TRUNCATE of a table is
    carried out;
    no_claim=the owner role is the next test's.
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
    """protects=criterion 1: each table refuses an UPDATE, a DELETE and a
    TRUNCATE for every role, the owner role among them;
    fails_when=either trigger of a table is gone, is off, or runs on
    fewer of the three;
    no_claim=that the function raises is shown by the owner role's test.
    """
    found = run_sql(
        "SELECT tgrelid::regclass::text, tgname, tgtype::int, tgenabled::text "
        "FROM pg_trigger WHERE NOT tgisinternal AND tgrelid::regclass::text = ANY(%s)",
        [list(ASSISTANT_TABLES)],
    )
    expected = set()
    for table in ASSISTANT_TABLES:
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
    company = UUID("01960000-0000-7000-8000-0000000000e3")
    run_sql("SELECT set_config('app.company_id', %s, true)", [str(company)], "owner")
    insert("company", {"id": company, "name": "Owner role questions"}, "owner")
    association = insert(
        "association",
        {
            "company_id": company,
            "name": "A Made-up Place",
            "kind": "hoa",
            "state": "TX",
        },
        "owner",
    )
    unit = insert(
        "unit",
        {
            "company_id": company,
            "association_id": association,
            "label": "1",
            "street": "1 Made-up Way",
            "city": "Springfield",
            "postal_code": "00000",
        },
        "owner",
    )
    made = one_of_each(company, association, unit, "owner")
    # A table with a foreign-key check still to come is not truncated at all.
    run_sql("SET CONSTRAINTS ALL IMMEDIATE", using="owner")
    for table in ASSISTANT_TABLES:
        for statement in (
            f"UPDATE {table} SET {CHANGES[table]} WHERE id = '{made[table]}'",
            f"DELETE FROM {table} WHERE id = '{made[table]}'",
            f"TRUNCATE {', '.join(ASSISTANT_TABLES)}",
        ):
            with (
                pytest.raises(ProgrammingError, match="is append-only"),
                transaction.atomic(using="owner"),
            ):
                run_sql(statement, using="owner")


def test_a_question_is_handled_once(two_companies: TwoCompanies) -> None:
    """protects=criterion 1: the database itself refuses a second handling
    of a question;
    fails_when=a second row of either kind is stored;
    no_claim=the command's own refusal is test_finish.py's.
    """
    company = two_companies.a
    made = _one(company)
    for kind, text in (("replied", "Again."), ("closed", None)):
        _refused(
            "owner_question_handling",
            handling_row(
                company.id,
                made["owner_question"],
                company.admin_id,
                kind=kind,
                reply=text,
            ),
            "owner_question_handling_question_uniq",
        )


def test_a_questions_home_is_a_home_of_its_association(
    two_companies: TwoCompanies,
) -> None:
    """protects=criterion 1: the database refuses a home of another
    association;
    fails_when=a question that names one association and a home of the
    other is stored;
    no_claim=nothing of who owns the home: that is the command's.
    """
    a = two_companies.a
    set_company(a.id)
    _refused(
        "owner_question",
        question_row(a.id, a_login(a.id), a.association_ids[0], a.unit_ids[1]),
        "owner_question_unit_id_same_association",
    )


def test_a_row_names_rows_of_its_own_company(two_companies: TwoCompanies) -> None:
    """protects=criterion 1 and ledger rule 8: every reference is to a row
    of the same company;
    fails_when=a question names the other company's login, or a handling
    its question or its staff member;
    no_claim=the shared fence test holds the list of the references.
    """
    a, b = two_companies.a, two_companies.b
    theirs = _one(b)
    their_login = a_login(b.id)
    mine = _one(a)
    _refused(
        "owner_question",
        question_row(a.id, their_login, a.association_ids[0], a.unit_ids[0]),
        "owner_question_portal_user_id_same_company",
    )
    _refused(
        "owner_question_handling",
        handling_row(a.id, theirs["owner_question"], a.admin_id),
        "owner_question_handling_question_id_same_company",
    )
    fresh = insert(
        "owner_question",
        question_row(a.id, a_login(a.id), a.association_ids[0], a.unit_ids[0]),
    )
    _refused(
        "owner_question_handling",
        handling_row(a.id, fresh, b.admin_id),
        "owner_question_handling_staff_user_id_same_company",
    )
    assert mine
    assert {
        ("owner_question", "portal_user_id", "portal_user"),
        ("owner_question", "association_id", "association"),
        ("owner_question", "unit_id", "unit"),
        ("owner_question_handling", "question_id", "owner_question"),
        ("owner_question_handling", "staff_user_id", "staff_user"),
    } <= SAME_COMPANY_REFERENCES


@pytest.mark.parametrize(
    ("columns", "constraint"),
    [
        ({"kind": "replied", "reply": None}, "reply_check"),
        ({"kind": "closed", "reply": "Words."}, "reply_check"),
        ({"kind": "replied", "reply": ""}, "reply_check"),
        ({"kind": "replied", "reply": "x" * (MAX_REPLY_LENGTH + 1)}, "reply_check"),
        ({"kind": "answered", "reply": None}, "kind_check"),
    ],
)
def test_a_handlings_text_goes_with_its_kind(
    two_companies: TwoCompanies, columns: dict[str, Any], constraint: str
) -> None:
    """protects=criterion 1: a reply has a text and a closing none;
    fails_when=the database stores a handling of another shape;
    no_claim=nothing of the text.
    """
    company = two_companies.a
    set_company(company.id)
    question = insert(
        "owner_question",
        question_row(
            company.id,
            a_login(company.id),
            company.association_ids[0],
            company.unit_ids[0],
        ),
    )
    _refused(
        "owner_question_handling",
        handling_row(company.id, question, company.admin_id, **columns),
        f"owner_question_handling_{constraint}",
    )
    assert HANDLING_KINDS == ["replied", "closed"]


@pytest.mark.parametrize("text", ["", "x" * (MAX_QUESTION_LENGTH + 1)])
def test_a_questions_text_has_a_length(two_companies: TwoCompanies, text: str) -> None:
    """protects=criterion 1: a question is 1 to 1,000 characters;
    fails_when=the database stores an empty or a longer one;
    no_claim=the endpoint's and the command's own limits are elsewhere.
    """
    a = two_companies.a
    set_company(a.id)
    row = question_row(
        a.id, a_login(a.id), a.association_ids[0], a.unit_ids[0], text=text
    )
    _refused("owner_question", row, "owner_question_text_check")
    assert not OwnerQuestion.objects.exists()
    assert not OwnerQuestionHandling.objects.exists()
