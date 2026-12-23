"""The two tables of the invoice agent in the database itself (A1-7, A1-8):
they are append-only for every role, they are fenced, an email is coded
once, and their checks keep a row well formed. Checked with rows written by
raw SQL, around the commands.
"""

from typing import Any
from uuid import UUID

import pytest
from django.db import IntegrityError, NotSupportedError, ProgrammingError, transaction

from agents.models import InboundEmail, InvoiceCoding
from conftest import TwoCompanies
from ledger.tests.books import run_sql
from tenancy.context import set_company

AGENT_TABLES = ("inbound_email", "invoice_coding")
OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000e1")


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def _rows(using: str = "default") -> dict[str, list[tuple[Any, ...]]]:
    return {
        table: run_sql(f"SELECT * FROM {table} ORDER BY id", using=using)
        for table in AGENT_TABLES
    }


def _insert(table: str, row: dict[str, Any], using: str = "default") -> UUID:
    columns = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    ((row_id,),) = run_sql(
        f"INSERT INTO {table} ({columns}) VALUES ({marks}) RETURNING id",
        list(row.values()),
        using,
    )
    inserted: UUID = row_id
    return inserted


def _email(company_id: UUID, **columns: Any) -> dict[str, Any]:
    return {
        "company_id": company_id,
        "source_key": "raw:1",
        "received_date": "2025-03-10",
        "from_address": "billing@example.com",
        "subject": "Invoice",
        "body": "An invoice",
        **columns,
    }


def _coding(
    company_id: UUID, email_id: UUID, agent_id: UUID, **columns: Any
) -> dict[str, Any]:
    return {
        "company_id": company_id,
        "email_id": email_id,
        "agent_id": agent_id,
        "outcome": "needs_person",
        "disposition": "declined",
        "proposal_id": None,
        "reason": "no association is named",
        "model": "stand-in",
        "prompt_version": "stand-in",
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
        **columns,
    }


def _refused(constraint: str, table: str, row: dict[str, Any]) -> None:
    """The insert is refused by the constraint with that name, and leaves
    the transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        _insert(table, row)
    assert _constraint(error.value) == constraint, (constraint, row)


# --- Append-only (A1-8) ----------------------------------------------------------


@pytest.mark.django_db
def test_emails_and_codings_cannot_be_changed_by_the_app_role(
    two_companies: TwoCompanies,
) -> None:
    """The app role cannot `UPDATE`, `DELETE` or `TRUNCATE` an email or a
    coding, by raw SQL or through the ORM."""
    set_company(two_companies.a.id)
    assert run_sql("SELECT current_user") == [("homeagent_app",)]
    stored = _rows()
    # Company A's two emails, the second of which a person set aside, and
    # its one coding.
    assert {table: len(rows) for table, rows in stored.items()} == {
        "inbound_email": 2,
        "invoice_coding": 1,
    }
    attempts = [
        "UPDATE inbound_email SET body = 'changed'",
        "UPDATE inbound_email SET source_key = 'changed'",
        "DELETE FROM inbound_email",
        "TRUNCATE inbound_email",
        "TRUNCATE inbound_email CASCADE",
        "UPDATE invoice_coding SET outcome = 'proposed'",
        "UPDATE invoice_coding SET reason = 'changed'",
        "DELETE FROM invoice_coding",
        "TRUNCATE invoice_coding",
        "TRUNCATE inbound_email, invoice_coding",
    ]
    for sql in attempts:
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            run_sql(sql)
    with pytest.raises(ProgrammingError), transaction.atomic():
        InboundEmail.objects.update(body="changed")
    with pytest.raises(ProgrammingError), transaction.atomic():
        InvoiceCoding.objects.update(reason="changed")
    # What references a coding is asked first, and no check does, so the ORM
    # gets as far as the database.
    with pytest.raises(ProgrammingError), transaction.atomic():
        InvoiceCoding.objects.all().delete()
    assert _rows() == stored


@pytest.mark.django_db
def test_the_app_role_holds_select_and_insert_alone() -> None:
    """What the migration leaves the app role on both tables: SELECT and
    INSERT, and nothing else."""
    for table in AGENT_TABLES:
        granted = {
            str(privilege)
            for (privilege,) in run_sql(
                "SELECT privilege_type FROM information_schema.role_table_grants "
                "WHERE grantee = 'homeagent_app' AND table_name = %s",
                [table],
            )
        }
        assert granted == {"SELECT", "INSERT"}, table


def _owner_rows() -> dict[str, UUID]:
    """A company with one email and its coding, written through the owner
    alias, which the fixtures' uncommitted rows are invisible to."""
    set_company(OWNER_COMPANY, using="owner")
    run_sql(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Management')",
        [OWNER_COMPANY],
        "owner",
    )
    ((agent_id,),) = run_sql(
        "INSERT INTO agent (company_id, name) VALUES (%s, 'Owner agent') RETURNING id",
        [OWNER_COMPANY],
        "owner",
    )
    email_id = _insert("inbound_email", _email(OWNER_COMPANY), "owner")
    coding_id = _insert(
        "invoice_coding", _coding(OWNER_COMPANY, email_id, agent_id), "owner"
    )
    return {"inbound_email": email_id, "invoice_coding": coding_id}


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_update_or_delete_an_email_or_a_coding() -> None:
    """The owner role is refused an `UPDATE` and a `DELETE` on both tables
    by their triggers."""
    ids = _owner_rows()
    assert run_sql("SELECT current_user", using="owner") == [("homeagent_owner",)]
    stored = _rows("owner")
    statements = [
        ("inbound_email", "UPDATE inbound_email SET body = 'changed' WHERE id = %s"),
        ("inbound_email", "DELETE FROM inbound_email WHERE id = %s"),
        (
            "invoice_coding",
            "UPDATE invoice_coding SET reason = 'changed' WHERE id = %s",
        ),
        ("invoice_coding", "DELETE FROM invoice_coding WHERE id = %s"),
    ]
    for table, sql in statements:
        with (
            pytest.raises(ProgrammingError, match=f"{table} is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, [ids[table]], "owner")
    assert _rows("owner") == stored


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_truncate_an_email_or_a_coding() -> None:
    """The owner role is refused a `TRUNCATE` of each table by its trigger.
    No row is inserted here: a truncate in the transaction of an insert
    fails earlier, on pending trigger events."""
    by_trigger = [
        (
            "invoice_coding",
            "TRUNCATE invoice_coding, invoice_check, invoice_check_ruling",
        ),
        ("invoice_coding", "TRUNCATE invoice_coding CASCADE"),
        (
            "inbound_email",
            (
                "TRUNCATE inbound_email, invoice_coding, email_handling, "
                "different_invoices, invoice_check, invoice_check_ruling, "
                "invoice_mistake"
            ),
        ),
        ("inbound_email", "TRUNCATE inbound_email CASCADE"),
    ]
    for table, sql in by_trigger:
        with (
            pytest.raises(ProgrammingError, match=f"{table} is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")
    # An email is referenced by its coding and by what a person did with
    # it, and a coding by its check, so PostgreSQL refuses to truncate either
    # alone before it asks any trigger; and so with every table of the
    # track record but one.
    for sql in (
        "TRUNCATE inbound_email",
        "TRUNCATE invoice_coding",
        "TRUNCATE invoice_coding, invoice_check",
        (
            "TRUNCATE inbound_email, invoice_coding, email_handling, "
            "different_invoices, invoice_check, invoice_check_ruling"
        ),
    ):
        with (
            pytest.raises(NotSupportedError, match="foreign key"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")


@pytest.mark.django_db
def test_both_tables_have_their_append_only_triggers() -> None:
    """Each table has its two triggers, enabled, on the function that
    raises for every role."""
    found = {
        (str(table), str(name), str(enabled), str(function))
        for table, name, enabled, function in run_sql(
            "SELECT c.relname, t.tgname, t.tgenabled, p.proname FROM pg_trigger t "
            "JOIN pg_class c ON c.oid = t.tgrelid JOIN pg_proc p ON p.oid = t.tgfoid "
            "WHERE NOT t.tgisinternal AND c.relname = ANY(%s)",
            [list(AGENT_TABLES)],
        )
    }
    assert found == {
        (table, f"{table}_{suffix}", "O", "agents_append_only")
        for table in AGENT_TABLES
        for suffix in ("immutable", "no_truncate")
    }


# --- What the database refuses (A1-7) -----------------------------------------


@pytest.mark.django_db
def test_the_database_refuses_a_coding_whose_fields_do_not_go_together(
    two_companies: TwoCompanies,
) -> None:
    """A row with a proposal and the outcome `needs_person`, with neither a
    proposal nor a reason, or with the outcome `proposed` and a disposition
    other than `coded`, is refused by the database; and so is a second
    coding of one email."""
    a = two_companies.a
    set_company(a.id)
    email_id = _insert("inbound_email", _email(a.id))

    def coding(**columns: Any) -> dict[str, Any]:
        return _coding(a.id, email_id, a.agent_id, **columns)

    # A proposal and the outcome needs_person.
    _refused(
        "invoice_coding_proposal_check",
        "invoice_coding",
        coding(proposal_id=a.proposal_id),
    )
    # Neither a proposal nor a reason, under either outcome.
    _refused("invoice_coding_reason_check", "invoice_coding", coding(reason=None))
    _refused(
        "invoice_coding_proposal_check",
        "invoice_coding",
        coding(outcome="proposed", disposition="coded", reason=None),
    )
    # The outcome proposed and a disposition other than coded.
    for disposition in ("declined", "invalid_answer", "blocked"):
        _refused(
            "invoice_coding_coded_check",
            "invoice_coding",
            coding(
                outcome="proposed",
                disposition=disposition,
                proposal_id=a.proposal_id,
                reason=None,
            ),
        )
    # The outcome needs_person and the disposition coded.
    _refused(
        "invoice_coding_coded_check", "invoice_coding", coding(disposition="coded")
    )
    # A proposal and a reason together.
    _refused(
        "invoice_coding_reason_check",
        "invoice_coding",
        coding(outcome="proposed", disposition="coded", proposal_id=a.proposal_id),
    )
    for constraint, columns in (
        ("invoice_coding_reason_check", {"reason": ""}),
        ("invoice_coding_reason_check", {"reason": "r" * 501}),
        ("invoice_coding_outcome_check", {"outcome": "approved"}),
        ("invoice_coding_disposition_check", {"disposition": "guessed"}),
        ("invoice_coding_tokens_check", {"input_tokens": -1}),
        ("invoice_coding_tokens_check", {"output_tokens": -1}),
        ("invoice_coding_tokens_check", {"cache_read_tokens": -1}),
        ("invoice_coding_tokens_check", {"cache_write_tokens": -1}),
        ("invoice_coding_model_check", {"model": ""}),
        ("invoice_coding_model_check", {"prompt_version": ""}),
    ):
        _refused(constraint, "invoice_coding", coding(**columns))

    # Both well-formed shapes are taken, and an email is coded once, whoever
    # codes it the second time and whatever the second coding says.
    _insert("invoice_coding", coding(reason="r" * 500))
    _refused("invoice_coding_email_uniq", "invoice_coding", coding())
    another_agent = _insert("agent", {"company_id": a.id, "name": "Another agent"})
    _refused(
        "invoice_coding_email_uniq",
        "invoice_coding",
        _coding(a.id, email_id, another_agent, disposition="refused", model="m"),
    )
    other = _insert("inbound_email", _email(a.id, source_key="raw:2"))
    _insert(
        "invoice_coding",
        _coding(
            a.id,
            other,
            a.agent_id,
            outcome="proposed",
            disposition="coded",
            proposal_id=a.proposal_id,
            reason=None,
        ),
    )


@pytest.mark.django_db
def test_the_database_refuses_an_email_out_of_bounds(
    two_companies: TwoCompanies,
) -> None:
    """Each length of an email is a constraint, and a source key is used
    once in a company."""
    a = two_companies.a
    set_company(a.id)
    for constraint, columns in (
        ("inbound_email_source_key_check", {"source_key": ""}),
        ("inbound_email_source_key_check", {"source_key": "k" * 201}),
        ("inbound_email_from_address_check", {"from_address": ""}),
        ("inbound_email_from_address_check", {"from_address": "f" * 321}),
        ("inbound_email_subject_check", {"subject": "s" * 501}),
        ("inbound_email_body_check", {"body": ""}),
        ("inbound_email_body_check", {"body": "b" * 20_001}),
    ):
        _refused(constraint, "inbound_email", _email(a.id, **columns))
    _insert(
        "inbound_email",
        _email(
            a.id,
            source_key="k" * 200,
            from_address="f" * 320,
            subject="",
            body="\U0001f600" * 20_000,
        ),
    )
    _insert("inbound_email", _email(a.id))
    _refused("inbound_email_company_source_key_uniq", "inbound_email", _email(a.id))
    # The key is the company and the source key alone: an email that differs
    # in everything else is refused all the same.
    _refused(
        "inbound_email_company_source_key_uniq",
        "inbound_email",
        _email(
            a.id,
            received_date="2025-03-11",
            from_address="other@example.com",
            subject="Another invoice",
            body="Another body",
        ),
    )


@pytest.mark.django_db
def test_a_coding_stays_inside_its_company(two_companies: TwoCompanies) -> None:
    """A coding of company A cannot name an email, an agent or a proposal
    of company B: each reference is a same-company one."""
    a, b = two_companies.a, two_companies.b
    set_company(a.id)
    email_id = _insert("inbound_email", _email(a.id))
    _refused(
        "invoice_coding_email_id_same_company",
        "invoice_coding",
        _coding(a.id, b.email_id, a.agent_id),
    )
    _refused(
        "invoice_coding_agent_id_same_company",
        "invoice_coding",
        _coding(a.id, email_id, b.agent_id),
    )
    _refused(
        "invoice_coding_proposal_id_same_company",
        "invoice_coding",
        _coding(
            a.id,
            email_id,
            a.agent_id,
            outcome="proposed",
            disposition="coded",
            proposal_id=b.proposal_id,
            reason=None,
        ),
    )
    # A row of another company is refused by the fence itself.
    with (
        pytest.raises(ProgrammingError, match="row-level security"),
        transaction.atomic(),
    ):
        _insert("inbound_email", _email(b.id, source_key="planted"))
