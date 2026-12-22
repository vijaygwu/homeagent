"""The two document tables in the database itself (D1-14): they are
append-only for every role, they are fenced, a title names one document of
an association, an amendment names a document of its own association, and
their columns and references keep a row well formed. Checked with rows
written by raw SQL, around the command.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import DatabaseError, IntegrityError, ProgrammingError, transaction

from actions.tests.world import World
from conftest import ApiClient, TwoCompanies
from documents.models import Document, DocumentSection
from documents.tests.support import (
    DOCUMENT_TABLES,
    document_rows,
    insert_document,
    insert_section,
    new_association,
    run_sql,
)
from tenancy.context import set_company

MODELS = (Document, DocumentSection)
# Rows the owner-role test makes for itself: the owner alias cannot see what
# the default connection has not committed.
OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000d9")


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
def test_document_tables_refuse_changes(world: World) -> None:
    """protects=a recorded document cannot be changed or damaged through
    the database;
    fails_when=an update, a delete, a truncate or a row outside the rules
    is accepted;
    no_claim=the owner role can still drop a trigger.
    """
    assert _current_user() == "homeagent_app"
    stored = document_rows()
    # The fixture's declaration and its amendment: two rows, three sections.
    assert [len(rows) for rows in stored.values()] == [2, 3]
    attempts = [
        "UPDATE document SET title = 'Another title'",
        "UPDATE document SET effective_date = '2021-01-01'",
        "UPDATE document SET created_at = now()",
        "DELETE FROM document",
        "DELETE FROM document WHERE kind = 'amendment'",
        "TRUNCATE document",
        "TRUNCATE document CASCADE",
        "UPDATE document_section SET body = 'Other words.'",
        "UPDATE document_section SET position = position + 10",
        "DELETE FROM document_section",
        "DELETE FROM document_section WHERE number = '2'",
        "TRUNCATE document_section",
        "TRUNCATE document, document_section",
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
    # Nothing references a section, so the ORM gets as far as the database.
    with pytest.raises(ProgrammingError), transaction.atomic():
        DocumentSection.objects.all().delete()
    assert document_rows() == stored


@pytest.mark.django_db
def test_a_document_row_keeps_the_rules(world: World) -> None:
    """Each of these, inserted by raw SQL, is refused by the database: a
    kind outside the six; an amendment with no `amends_id` and a
    declaration with one; an `amends_id` of another association; a second
    document with one title in an association; an empty title and one of
    201 characters; and an actor that does not match its id. Each insert
    differs from one that is accepted in the one thing that is wrong."""
    company_id = world.company.id
    mine, other = new_association(world.admin), new_association(world.admin)
    scope = (company_id, mine)
    declaration = insert_document(*scope, title="Declaration of Raw Lake")
    theirs = insert_document(company_id, other)

    for kind in ("policy", "Declaration", ""):
        _refused("document_kind_check", insert_document, *scope, kind=kind)
    for kind in ("bylaws", "rules", "insurance_summary", "reserve_study"):
        insert_document(*scope, kind=kind)
    # An amendment names what it amends, and no other kind does.
    _refused("document_amends_id_check", insert_document, *scope, kind="amendment")
    for kind in ("declaration", "rules"):
        _refused(
            "document_amends_id_check",
            insert_document,
            *scope,
            kind=kind,
            amends_id=declaration,
        )
    amendment = insert_document(*scope, kind="amendment", amends_id=declaration)
    # A document of another association of the same company cannot be
    # amended from here; one that does not exist cannot either.
    _refused(
        "document_amends_id_same_association",
        insert_document,
        *scope,
        kind="amendment",
        amends_id=theirs,
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        insert_document(*scope, kind="amendment", amends_id=uuid4())
    # A title names one document of an association, whatever its kind; the
    # same title in another association is another document.
    for kind, amends_id in (("declaration", None), ("amendment", declaration)):
        _refused(
            "document_association_title_uniq",
            insert_document,
            *scope,
            title="Declaration of Raw Lake",
            kind=kind,
            amends_id=amends_id,
        )
    insert_document(company_id, other, title="Declaration of Raw Lake")
    # A title is 1 to 200 characters.
    for title in ("", "t" * 201):
        _refused("document_title_check", insert_document, *scope, title=title)
    insert_document(*scope, title="t" * 200)
    insert_document(*scope, title="t")
    # The actor's id is null exactly when the actor is the system.
    staff = world.staff_ids["admin"]
    _refused(
        "document_recorded_by_id_check", insert_document, *scope, recorded_by_id=staff
    )
    _refused(
        "document_recorded_by_id_check",
        insert_document,
        *scope,
        recorded_by_type="staff",
    )
    _refused(
        "document_recorded_by_type_check",
        insert_document,
        *scope,
        recorded_by_type="owner",
        recorded_by_id=staff,
    )
    insert_document(*scope, recorded_by_type="staff", recorded_by_id=staff)
    insert_document(*scope, recorded_by_type="agent", recorded_by_id=world.agent.id)
    assert Document.objects.filter(association_id=mine).count() == 10
    assert Document.objects.get(pk=amendment).amends_id == declaration


@pytest.mark.django_db
def test_a_section_row_keeps_the_rules(world: World) -> None:
    """Each of these, inserted by raw SQL, is refused by the database: a
    section with `position` 0; a second section with one position, and one
    with one number, in a document; a section whose `association_id` is not
    its document's; an empty heading or body; a heading of 201 characters
    and a body of 20,001; a number of 21 characters, an empty one, and one
    with a space or with a letter that is not ASCII."""
    company_id = world.company.id
    mine, other = new_association(world.admin), new_association(world.admin)
    document = insert_document(company_id, mine)
    theirs = insert_document(company_id, other)
    scope = (company_id, mine, document)
    insert_section(*scope, position=1, number="4.3")

    for position in (0, -1):
        _refused(
            "document_section_position_check",
            insert_section,
            *scope,
            position=position,
            number="9",
        )
    # One section at a place and one of a number, in a document; the same
    # place and the same number in another document are other sections.
    _refused(
        "document_section_document_position_uniq",
        insert_section,
        *scope,
        position=1,
        number="5",
    )
    _refused(
        "document_section_document_number_uniq",
        insert_section,
        *scope,
        position=2,
        number="4.3",
    )
    insert_section(company_id, other, theirs, position=1, number="4.3")
    # A section belongs to its document's association.
    _refused(
        "document_section_document_id_same_association",
        insert_section,
        company_id,
        other,
        document,
        position=2,
        number="5",
    )
    _refused(
        "document_section_document_id_same_association",
        insert_section,
        company_id,
        mine,
        theirs,
        position=2,
        number="5",
    )
    # A heading is 1 to 200 characters and a body 1 to 20,000.
    for heading in ("", "h" * 201):
        _refused(
            "document_section_heading_check",
            insert_section,
            *scope,
            position=2,
            number="5",
            heading=heading,
        )
    for body in ("", "b" * 20_001):
        _refused(
            "document_section_body_check",
            insert_section,
            *scope,
            position=2,
            number="5",
            body=body,
        )
    insert_section(*scope, position=2, number="5", heading="h" * 200, body="b" * 20_000)
    # A number is 1 to 20 ASCII letters, digits and dots.
    for number in ("1" * 21, "", "4 3", " 4.3", "4.3 ", "4/3", "4-3", "4.é", "４.3"):
        _refused(
            "document_section_number_check",
            insert_section,
            *scope,
            position=3,
            number=number,
        )
    for position, number in enumerate(("1" * 20, "A.b.3", "Z", "7"), start=3):
        insert_section(*scope, position=position, number=number)
    assert DocumentSection.objects.filter(document_id=document).count() == 6
    # A section added by raw SQL to a recorded document is not stopped by
    # the database: only the command inserts, and it inserts a document
    # whole. The spec leaves this out of scope.


def _owner_documents() -> dict[str, UUID]:
    """A company with one document of one section, written through the
    owner alias. Returns the id of the row in each of the two tables."""
    set_company(OWNER_COMPANY, using="owner")
    run_sql(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Paper Management')",
        [OWNER_COMPANY],
        using="owner",
    )
    ((association_id,),) = run_sql(
        "INSERT INTO association (company_id, name, kind, state) "
        "VALUES (%s, 'Owner Paper Association', 'hoa', 'TX') RETURNING id",
        [OWNER_COMPANY],
        using="owner",
    )
    document = insert_document(OWNER_COMPANY, association_id, using="owner")
    section = insert_section(OWNER_COMPANY, association_id, document, using="owner")
    return {"document": document, "document_section": section}


@pytest.mark.django_db(databases=["default", "owner"])
def test_document_rows_cannot_be_changed_by_the_owner_role() -> None:
    """The owner role, which holds every privilege, is refused an `UPDATE`
    and a `DELETE` on each of the two tables by their triggers, which raise
    the table's name."""
    row_ids = _owner_documents()
    assert _current_user("owner") == "homeagent_owner"
    assert set(row_ids) == set(DOCUMENT_TABLES)
    stored = document_rows("owner")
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
        "UPDATE document SET title = 'Another title'",
        "UPDATE document_section SET body = 'Other words.'",
    ):
        with (
            pytest.raises(ProgrammingError, match="is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")
    assert document_rows("owner") == stored


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_truncate_the_document_tables() -> None:
    """The owner role is refused a `TRUNCATE` of each of the two tables by
    its own trigger. The two together, with and without `CASCADE`, are
    refused by the trigger on the first table named."""
    # No fixture and no insert in this test: a TRUNCATE in the transaction
    # of an insert fails earlier, on pending trigger events.
    assert _current_user("owner") == "homeagent_owner"
    for sql, table in (
        (
            (
                "TRUNCATE document, document_section, inspection_rule, "
                "inspection_finding, violation_notice, violation_notice_sighting, "
                "photograph_reading_rule, architectural_decision, "
                "association_rule"
            ),
            "document",
        ),
        ("TRUNCATE document, document_section CASCADE", "document"),
        ("TRUNCATE document CASCADE", "document"),
        ("TRUNCATE document_section", "document_section"),
        ("TRUNCATE document_section CASCADE", "document_section"),
        (
            (
                "TRUNCATE document_section, document, inspection_rule, "
                "inspection_finding, violation_notice, violation_notice_sighting, "
                "photograph_reading_rule, architectural_decision, "
                "association_rule"
            ),
            "document_section",
        ),
    ):
        with (
            pytest.raises(ProgrammingError, match=f"{table} is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")
    # On its own, document is refused before its trigger is asked: the
    # sections reference it.
    with pytest.raises(DatabaseError) as error, transaction.atomic(using="owner"):
        run_sql("TRUNCATE document", using="owner")
    assert "append-only" not in str(error.value)


@pytest.mark.django_db
def test_document_triggers_and_privileges_exist() -> None:
    """Each of the two tables has its two append-only triggers, enabled,
    which call the app's own function, and the app role holds SELECT and
    INSERT on it and nothing else."""
    triggers = run_sql(
        "SELECT tgrelid::regclass::text, tgname, tgenabled, p.proname "
        "FROM pg_trigger t JOIN pg_proc p ON p.oid = t.tgfoid "
        "WHERE tgrelid::regclass::text = ANY(%s) AND NOT tgisinternal "
        "ORDER BY 1, 2",
        [list(DOCUMENT_TABLES)],
    )
    assert triggers == [
        (table, f"{table}_{suffix}", "O", "document_append_only")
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
    # Both tables are fenced, and the fence is forced on the owner too.
    flags = run_sql(
        "SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class "
        "WHERE relname = ANY(%s) ORDER BY 1",
        [list(DOCUMENT_TABLES)],
    )
    assert flags == [(table, True, True) for table in sorted(DOCUMENT_TABLES)]


# --- The fence ----------------------------------------------------------------


@pytest.mark.django_db
def test_documents_are_fenced(
    two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """protects=a company reads only its own documents, in lists, by id and
    in search;
    fails_when=another company's document or section is returned anywhere;
    no_claim=two companies from the fixture.
    """
    a, b = two_companies.a, two_companies.b
    for company, other in ((a, b), (b, a)):
        # By raw SQL: its own two documents and three sections, and nothing
        # of the other company's, also when asked for by id.
        set_company(company.id)
        own = document_rows()
        assert [len(rows) for rows in own.values()] == [2, 3]
        assert {row[0] for row in own["document"]} == {
            company.document_id,
            company.amendment_id,
        }
        for table in DOCUMENT_TABLES:
            assert run_sql(f"SELECT DISTINCT company_id FROM {table}") == [
                (company.id,)
            ]
            assert (
                run_sql(f"SELECT 1 FROM {table} WHERE company_id = %s", [other.id])
                == []
            )
        assert (
            run_sql("SELECT 1 FROM document WHERE id = %s", [other.document_id]) == []
        )
        assert (
            run_sql(
                "SELECT 1 FROM document_section WHERE document_id = %s",
                [other.document_id],
            )
            == []
        )
        # A row of the other company cannot be written from here, and a row
        # of this company cannot name the other's association or document.
        with (
            pytest.raises(ProgrammingError, match="row-level security"),
            transaction.atomic(),
        ):
            insert_document(other.id, other.association_ids[0])
        with (
            pytest.raises(ProgrammingError, match="row-level security"),
            transaction.atomic(),
        ):
            insert_section(other.id, other.association_ids[0], other.document_id)
        _refused(
            "document_association_id_same_company",
            insert_document,
            company.id,
            other.association_ids[0],
        )
        _refused(
            "document_amends_id_same_company",
            insert_document,
            company.id,
            company.association_ids[0],
            kind="amendment",
            amends_id=other.document_id,
        )
        _refused(
            "document_section_document_id_same_company",
            insert_section,
            company.id,
            company.association_ids[0],
            other.document_id,
            position=9,
            number="9",
        )
        _refused(
            "document_section_association_id_same_company",
            insert_section,
            company.id,
            other.association_ids[0],
            company.document_id,
            position=9,
            number="9",
        )
        assert document_rows() == own

    set_company(None)
    for table in DOCUMENT_TABLES:
        assert run_sql(f"SELECT 1 FROM {table}") == []

    # Through every endpoint: each company's admin reads its own documents
    # and gets a 404 for the other's, whose text a search never finds. Both
    # fixtures' sections hold the word "leash".
    for company, other in ((a, b), (b, a)):
        client = ApiClient()
        assert client.login(company.admin_email).status_code == 200
        own_association, their_association = (
            company.association_ids[0],
            other.association_ids[0],
        )
        listed = client.get(f"/api/associations/{own_association}/documents")
        assert listed.status_code == 200
        assert [item["id"] for item in listed.json()["items"]] == [
            str(company.document_id),
            str(company.amendment_id),
        ]
        assert listed.json()["association"]["id"] == str(own_association)
        for document_id in (company.document_id, company.amendment_id):
            read = client.get(f"/api/documents/{document_id}")
            assert read.status_code == 200
            assert read.json()["association_id"] == str(own_association)
        found = client.get(
            f"/api/associations/{own_association}/document-search", {"q": "leash"}
        )
        assert found.status_code == 200
        assert [hit["document_id"] for hit in found.json()["items"]] == [
            str(company.document_id)
        ]
        for path, query in (
            (f"/api/associations/{their_association}/documents", None),
            (f"/api/documents/{other.document_id}", None),
            (f"/api/documents/{other.amendment_id}", None),
            (f"/api/associations/{their_association}/document-search", {"q": "leash"}),
        ):
            answer = client.get(path, query)
            assert answer.status_code == 404, path
            assert answer.json() == {"detail": "not found"}
