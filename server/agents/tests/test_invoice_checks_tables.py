"""The three tables of the invoice agent's track record, and the column of
a coding beside them, in the database itself: append-only for every role,
fenced, and each rule of their columns held
(docs/specs/a1-agent-track-record.md, criterion 1). The rows are written by
raw SQL, around the commands, as the owner role: the rules are the
database's and not the app role's grants.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import IntegrityError, NotSupportedError, ProgrammingError, transaction

from agents.models import InvoiceCheck, InvoiceCheckRuling, InvoiceMistake
from agents.tests.check_rows import (
    CHECK_TABLES,
    NO_BILL,
    an_email,
    bill_columns,
    check_row,
    coding_row,
    mistake_row,
    one_of_each,
    ruling_row,
)
from conftest import TwoCompanies
from correspondence.tests.raw_rows import insert
from ledger.tests.books import run_sql
from tenancy.context import set_company

OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000ea")
OTHER_COMPANY = UUID("01960000-0000-7000-8000-0000000000eb")


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def _rows(using: str = "default") -> dict[str, list[tuple[Any, ...]]]:
    return {
        table: run_sql(f"SELECT * FROM {table} ORDER BY id", using=using)
        for table in CHECK_TABLES
    }


def _refused(constraint: str, table: str, row: dict[str, Any]) -> None:
    """The owner role's insert is refused by the constraint with that name,
    and leaves the transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic(using="owner"):
        insert(table, row, "owner")
    assert _constraint(error.value) == constraint, (constraint, row)


def _taken(table: str, row: dict[str, Any]) -> None:
    """The same insert is taken, and then taken back."""
    with transaction.atomic(using="owner"):
        insert(table, row, "owner")
        transaction.set_rollback(True, using="owner")


def _owner_company(company_id: UUID, name: str) -> dict[str, Any]:
    """A company with what the three tables refer to, written through the
    owner alias, which the fixtures' uncommitted rows are invisible to."""
    owner = "owner"
    set_company(company_id, using=owner)
    run_sql("INSERT INTO company (id, name) VALUES (%s, %s)", [company_id, name], owner)
    second = insert(
        "staff_user",
        {
            "company_id": company_id,
            "email": f"raw-check-{uuid4().hex}@example.com",
            "password": "unusable",
            "role": "accountant",
        },
        owner,
    )
    third = insert(
        "staff_user",
        {
            "company_id": company_id,
            "email": f"raw-check-{uuid4().hex}@example.com",
            "password": "unusable",
            "role": "manager",
        },
        owner,
    )
    insert("agent", {"company_id": company_id, "name": "Raw agent"}, owner)
    association = insert(
        "association",
        {
            "company_id": company_id,
            "name": f"{name} Court",
            "kind": "hoa",
            "state": "TX",
        },
        owner,
    )
    fund = insert(
        "ledger_fund",
        {
            "company_id": company_id,
            "association_id": association,
            "code": "operating",
            "name": "Operating fund",
        },
        owner,
    )
    insert(
        "ledger_account",
        {
            "company_id": company_id,
            "association_id": association,
            "fund_id": fund,
            "code": "6100",
            "name": "Landscaping",
            "type": "expense",
            "role": "expense_landscaping",
            "subledger": "none",
        },
        owner,
    )
    insert(
        "vendor",
        {"company_id": company_id, "name": f"{name} Lawns", "trade": "landscaping"},
        owner,
    )
    email = an_email(company_id, owner)
    return {
        "bill": bill_columns(company_id, owner),
        "email": email,
        "coding": insert(
            "invoice_coding", coding_row(company_id, email, using=owner), owner
        ),
        "staff": second,
        "other_staff": third,
    }


# --- Append-only and fenced ---------------------------------------------------------


@pytest.mark.django_db
def test_no_role_of_the_app_changes_a_row(two_companies: TwoCompanies) -> None:
    """protects=criterion 1: what a person entered, how one ruled and what
    one reported stay as they were;
    fails_when=the app role's `UPDATE`, `DELETE` or `TRUNCATE` of one of the
    three tables is carried out, by raw SQL or through the ORM, it holds
    another privilege than `SELECT` and `INSERT`, or a row is not as it was;
    no_claim=one row of each table.
    """
    a = two_companies.a
    set_company(a.id)
    one_of_each(a.id)
    assert run_sql("SELECT current_user") == [("homeagent_app",)]
    stored = _rows()
    assert all(len(rows) == 1 for rows in stored.values())
    for sql in (
        "UPDATE invoice_check SET differs = ARRAY['amount']",
        "UPDATE invoice_check_ruling SET verdict = 'agent_wrong'",
        "UPDATE invoice_mistake SET note = 'changed'",
        *(f"DELETE FROM {table}" for table in CHECK_TABLES),
        *(f"TRUNCATE {table} CASCADE" for table in CHECK_TABLES),
        f"TRUNCATE {', '.join(CHECK_TABLES)}",
    ):
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            run_sql(sql)
    with pytest.raises(ProgrammingError), transaction.atomic():
        InvoiceCheck.objects.update(differs=["amount"])
    with pytest.raises(ProgrammingError), transaction.atomic():
        InvoiceCheckRuling.objects.all().delete()
    with pytest.raises(ProgrammingError), transaction.atomic():
        InvoiceMistake.objects.all().delete()
    assert _rows() == stored
    for table in CHECK_TABLES:
        granted = {
            str(privilege)
            for (privilege,) in run_sql(
                "SELECT privilege_type FROM information_schema.role_table_grants "
                "WHERE grantee = 'homeagent_app' AND table_name = %s",
                [table],
            )
        }
        assert granted == {"SELECT", "INSERT"}, table


@pytest.mark.django_db(databases=["default", "owner"])
def test_the_owner_role_changes_no_row() -> None:
    """protects=criterion 1: the three tables are append-only for every
    role, the owner role included;
    fails_when=the owner role's `UPDATE` or `DELETE` of a row is carried
    out, or is refused by anything but the table's own trigger;
    no_claim=rows written through the owner alias, in this test.
    """
    made = _owner_company(OWNER_COMPANY, "Owner Checks")
    check = insert(
        "invoice_check",
        check_row(
            OWNER_COMPANY, made["email"], made["coding"], made["staff"], **made["bill"]
        ),
        "owner",
    )
    insert(
        "invoice_check_ruling", ruling_row(OWNER_COMPANY, check, made["staff"]), "owner"
    )
    insert(
        "invoice_mistake",
        mistake_row(OWNER_COMPANY, made["email"], made["staff"]),
        "owner",
    )
    assert run_sql("SELECT current_user", using="owner") == [("homeagent_owner",)]
    stored = _rows("owner")
    for table in CHECK_TABLES:
        for sql in (
            f"UPDATE {table} SET created_at = now()",
            f"DELETE FROM {table}",
        ):
            with (
                pytest.raises(ProgrammingError, match=f"{table} is append-only"),
                transaction.atomic(using="owner"),
            ):
                run_sql(sql, using="owner")
    assert _rows("owner") == stored


@pytest.mark.django_db(databases=["default", "owner"])
def test_the_owner_role_empties_no_table() -> None:
    """protects=criterion 1: no `TRUNCATE` empties one of the three;
    fails_when=the owner role's truncate of a table is carried out, or ends
    in anything but that table's trigger; or the checks are emptied without
    naming the rulings, which refer to them;
    no_claim=no row is inserted here: a truncate in the transaction of an
    insert fails earlier, on pending trigger events.
    """
    for table, sql in (
        ("invoice_check", "TRUNCATE invoice_check, invoice_check_ruling"),
        ("invoice_check", "TRUNCATE invoice_check CASCADE"),
        ("invoice_check_ruling", "TRUNCATE invoice_check_ruling"),
        ("invoice_mistake", "TRUNCATE invoice_mistake"),
    ):
        with (
            pytest.raises(ProgrammingError, match=f"{table} is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")
    with (
        pytest.raises(NotSupportedError, match="foreign key"),
        transaction.atomic(using="owner"),
    ):
        run_sql("TRUNCATE invoice_check", using="owner")


@pytest.mark.django_db
def test_neither_company_reads_the_others(two_companies: TwoCompanies) -> None:
    """protects=criterion 1 and the company fence: a company reads its own
    checks, rulings and mistakes, and writes none for another;
    fails_when=a row of company B is read with company A set, or the other
    way round, a row is read with no company set, or a row of B is taken
    while A is set;
    no_claim=one row of each table for each of two companies.
    """
    ids = {}
    for company in (two_companies.a, two_companies.b):
        set_company(company.id)
        ids[company.id] = one_of_each(company.id)
    for company in (two_companies.a, two_companies.b):
        set_company(company.id)
        for table in CHECK_TABLES:
            assert run_sql(f"SELECT id, company_id FROM {table}") == [
                (ids[company.id][table], company.id)
            ], table
    # Company B is set: a row of company A's is refused by the fence.
    a = two_companies.a
    with (
        pytest.raises(ProgrammingError, match="row-level security"),
        transaction.atomic(),
    ):
        insert(
            "invoice_mistake",
            mistake_row(a.id, a.email_id, a.admin_id),
        )
    set_company(None)
    for table in CHECK_TABLES:
        assert run_sql(f"SELECT id FROM {table}") == [], table


# --- The rules of the columns ---------------------------------------------------------


@pytest.mark.django_db(databases=["default", "owner"])
def test_each_rule_of_a_check_is_the_databases() -> None:
    """protects=criterion 1: a check holds the six parts of a bill or says
    that there is none, and differs in names of the list, each once, with
    `not_a_bill` alone exactly where the person said so;
    fails_when=the owner role writes a check that breaks one of the rules
    below, or one that breaks none is refused;
    no_claim=each rule broken alone, on a row that is right otherwise.
    """
    made = _owner_company(OWNER_COMPANY, "Owner Checks")

    def row(**columns: Any) -> dict[str, Any]:
        return check_row(
            OWNER_COMPANY,
            made["email"],
            made["coding"],
            made["staff"],
            **{**made["bill"], **columns},
        )

    none = {**NO_BILL, "not_a_bill": True, "differs": ["not_a_bill"]}
    # What is right is taken, or the refusals below would prove nothing.
    _taken("invoice_check", row())
    _taken("invoice_check", row(**none))
    _taken("invoice_check", row(differs=["amount", "account"]))
    _taken("invoice_check", row(invoice_number="n" * 100, amount_cents=10**12))

    bill = "invoice_check_bill_check"
    for column in made["bill"]:
        # One of the six left out, and one of the six given with no bill.
        _refused(bill, "invoice_check", row(**{column: None}))
        _refused(bill, "invoice_check", row(**{**none, column: made["bill"][column]}))
    _refused(bill, "invoice_check", row(**NO_BILL))
    _refused("invoice_check_number_check", "invoice_check", row(invoice_number=""))
    _refused(
        "invoice_check_number_check", "invoice_check", row(invoice_number="n" * 101)
    )
    for amount in (0, -1, 10**12 + 1):
        _refused(
            "invoice_check_amount_check", "invoice_check", row(amount_cents=amount)
        )
    for differs in (
        ["description"],
        ["amount", "amount"],
        ["amount", None],
        ["Amount"],
    ):
        _refused("invoice_check_differs_check", "invoice_check", row(differs=differs))
    for change in (
        {**none, "differs": []},
        {**none, "differs": ["amount"]},
        {**none, "differs": ["amount", "not_a_bill"]},
        {"differs": ["not_a_bill"]},
        {"differs": ["amount", "not_a_bill"]},
    ):
        _refused("invoice_check_not_a_bill_check", "invoice_check", row(**change))

    # An email is checked once, whoever checks it the second time.
    insert("invoice_check", row(), "owner")
    _refused(
        "invoice_check_email_uniq",
        "invoice_check",
        row(**none, staff_user_id=made["other_staff"]),
    )


@pytest.mark.django_db(databases=["default", "owner"])
def test_each_rule_of_a_ruling_and_a_mistake_is_the_databases() -> None:
    """protects=criterion 1: a check has at most two rulings, each another
    person's, and an email one mistake, which names a field or says
    something;
    fails_when=the owner role writes a ruling or a mistake that breaks one
    of the rules below, or one that breaks none is refused;
    no_claim=each rule broken alone, on a row that is right otherwise.
    """
    made = _owner_company(OWNER_COMPANY, "Owner Checks")
    check = insert(
        "invoice_check",
        check_row(
            OWNER_COMPANY, made["email"], made["coding"], made["staff"], **made["bill"]
        ),
        "owner",
    )

    def ruling(staff: str = "staff", **columns: Any) -> dict[str, Any]:
        return ruling_row(OWNER_COMPANY, check, made[staff], **columns)

    for number in (0, 3):
        _refused(
            "invoice_check_ruling_number_check",
            "invoice_check_ruling",
            ruling(number=number),
        )
    _refused(
        "invoice_check_ruling_verdict_check",
        "invoice_check_ruling",
        ruling(verdict="both_wrong"),
    )
    insert("invoice_check_ruling", ruling(), "owner")
    _refused(
        "invoice_check_ruling_number_uniq",
        "invoice_check_ruling",
        ruling("other_staff"),
    )
    _refused(
        "invoice_check_ruling_staff_uniq", "invoice_check_ruling", ruling(number=2)
    )
    insert(
        "invoice_check_ruling",
        ruling("other_staff", number=2, verdict="agent_wrong"),
        "owner",
    )

    def mistake(**columns: Any) -> dict[str, Any]:
        return mistake_row(OWNER_COMPANY, made["email"], made["staff"], **columns)

    _taken("invoice_mistake", mistake(fields=[], note="n" * 500))
    _taken("invoice_mistake", mistake(fields=["not_a_bill", "amount"]))
    for note in ("", "n" * 501):
        _refused("invoice_mistake_note_check", "invoice_mistake", mistake(note=note))
    _refused("invoice_mistake_says_check", "invoice_mistake", mistake(fields=[]))
    for fields in (["description"], ["amount", "amount"], [None]):
        _refused(
            "invoice_mistake_fields_check", "invoice_mistake", mistake(fields=fields)
        )
    insert("invoice_mistake", mistake(), "owner")
    _refused(
        "invoice_mistake_email_uniq",
        "invoice_mistake",
        mistake(staff_user_id=made["other_staff"]),
    )


@pytest.mark.django_db(databases=["default", "owner"])
def test_a_coding_that_needs_a_person_is_never_picked() -> None:
    """protects=criterion 1: only a bill the agent proposed is picked for a
    check;
    fails_when=the owner role writes a coding that needs a person with
    `drawn` true, or one with `drawn` false or null is refused;
    no_claim=the draw itself is `actions/draw.py`'s, held by its own test.
    """
    _owner_company(OWNER_COMPANY, "Owner Checks")
    email = an_email(OWNER_COMPANY, "owner")
    row = coding_row(OWNER_COMPANY, email, using="owner")
    for drawn in (None, False):
        _taken("invoice_coding", {**row, "drawn": drawn})
    _refused("invoice_coding_drawn_check", "invoice_coding", {**row, "drawn": True})


@pytest.mark.django_db(databases=["default", "owner"])
def test_every_reference_stays_inside_its_company() -> None:
    """protects=criterion 1 and the company fence: a check, a ruling and a
    mistake name rows of their own company alone;
    fails_when=one of the ten references of the three tables takes a row of
    another company, or is refused by anything but its own same-company
    key;
    no_claim=the owner role, whom no policy keeps from the other's rows
    here: the keys are what refuses.
    """
    other = _owner_company(OTHER_COMPANY, "Other Checks")
    other_check = insert(
        "invoice_check",
        check_row(
            OTHER_COMPANY,
            other["email"],
            other["coding"],
            other["staff"],
            **other["bill"],
        ),
        "owner",
    )
    made = _owner_company(OWNER_COMPANY, "Owner Checks")

    def row(**columns: Any) -> dict[str, Any]:
        return check_row(
            OWNER_COMPANY,
            made["email"],
            made["coding"],
            made["staff"],
            **{**made["bill"], **columns},
        )

    for column, theirs in (
        ("email_id", other["email"]),
        ("coding_id", other["coding"]),
        ("association_id", other["bill"]["association_id"]),
        ("vendor_id", other["bill"]["vendor_id"]),
        ("expense_account_id", other["bill"]["expense_account_id"]),
        ("staff_user_id", other["staff"]),
    ):
        _refused(
            f"invoice_check_{column}_same_company",
            "invoice_check",
            row(**{column: theirs}),
        )
    check = insert("invoice_check", row(), "owner")
    for change in ({"check_id": other_check}, {"staff_user_id": other["staff"]}):
        (column,) = change
        _refused(
            f"invoice_check_ruling_{column}_same_company",
            "invoice_check_ruling",
            {**ruling_row(OWNER_COMPANY, check, made["staff"]), **change},
        )
    for change in ({"email_id": other["email"]}, {"staff_user_id": other["staff"]}):
        (column,) = change
        _refused(
            f"invoice_mistake_{column}_same_company",
            "invoice_mistake",
            {**mistake_row(OWNER_COMPANY, made["email"], made["staff"]), **change},
        )


@pytest.mark.django_db
def test_each_table_has_its_append_only_triggers() -> None:
    """protects=criterion 1: each table's two triggers stand, enabled;
    fails_when=one is missing or disabled, or calls another function than
    the one that raises for every role;
    no_claim=none beyond protects.
    """
    found = {
        (str(table), str(name), str(enabled), str(function))
        for table, name, enabled, function in run_sql(
            "SELECT c.relname, t.tgname, t.tgenabled, p.proname FROM pg_trigger t "
            "JOIN pg_class c ON c.oid = t.tgrelid JOIN pg_proc p ON p.oid = t.tgfoid "
            "WHERE NOT t.tgisinternal AND c.relname = ANY(%s)",
            [list(CHECK_TABLES)],
        )
    }
    assert found == {
        (table, f"{table}_{suffix}", "O", "agents_append_only")
        for table in CHECK_TABLES
        for suffix in ("immutable", "no_truncate")
    }
