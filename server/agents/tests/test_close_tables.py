"""The table of the close agent's preparations in the database itself
(CD-5): it is append-only for every role, it is fenced, it holds one row
to an association, a month and a number, and its checks keep each outcome
to the fields it has. Checked with rows written by raw SQL, around the
command."""

import json
from typing import Any
from uuid import UUID

import pytest
from django.db import (
    DataError,
    IntegrityError,
    NotSupportedError,
    ProgrammingError,
    transaction,
)

from agents.models import ClosePreparation
from conftest import ApiClient, CompanyData, TwoCompanies
from ledger.tests.books import run_sql
from tenancy.context import set_company
from tenancy.tests.test_fence import FENCED_TABLES, SAME_COMPANY_REFERENCES

TABLE = "close_preparation"
OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000c5")
STEPS = [
    {
        "command": "close_period",
        "proposal_id": "01960000-0000-7000-8000-000000000001",
    }
]
SHEET = {"month": "2025-01", "entries": 1, "accounts": []}


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def _rows(using: str = "default") -> list[tuple[Any, ...]]:
    return run_sql(f"SELECT * FROM {TABLE} ORDER BY id", using=using)


def _insert(row: dict[str, Any], using: str = "default") -> UUID:
    columns = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    ((row_id,),) = run_sql(
        f"INSERT INTO {TABLE} ({columns}) VALUES ({marks}) RETURNING id",
        list(row.values()),
        using,
    )
    inserted: UUID = row_id
    return inserted


def _needs_person(
    company_id: UUID, association_id: UUID, period_id: Any, **columns: Any
) -> dict[str, Any]:
    return {
        "company_id": company_id,
        "association_id": association_id,
        "period_id": period_id,
        "number": 1,
        "outcome": "needs_person",
        "reason": "not_tied",
        "steps": "[]",
        "sheet": None,
        "figures_sha256": None,
        **columns,
    }


def _prepared(
    company_id: UUID, association_id: UUID, period_id: Any, **columns: Any
) -> dict[str, Any]:
    return _needs_person(
        company_id,
        association_id,
        period_id,
        **{
            "outcome": "prepared",
            "reason": None,
            "steps": json.dumps(STEPS),
            "sheet": json.dumps(SHEET),
            "figures_sha256": "a" * 64,
            **columns,
        },
    )


def _period(association_id: UUID, month: str = "2025-01") -> UUID:
    ((period_id,),) = run_sql(
        "SELECT id FROM ledger_period WHERE association_id = %s AND first_day = %s",
        [association_id, f"{month}-01"],
    )
    found: UUID = period_id
    return found


def _refused(constraint: str, row: dict[str, Any]) -> None:
    """The insert is refused by the constraint with that name, and leaves
    the transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        _insert(row)
    assert _constraint(error.value) == constraint, (constraint, row)


@pytest.mark.django_db
def test_the_fence_test_knows_the_table_and_the_fixture_holds_a_row(
    two_companies: TwoCompanies,
) -> None:
    """protects=the fence's own tests try this table as they try every
    other: they know it, its two references, and a row of it to try;
    fails_when=the table is not among the fenced tables with one row for a
    company of the fixture, a reference of it is not among the
    same-company ones, or the fixture's row is not the second
    association's open February 2025, which needs a person since the
    books do not tie, as number 1;
    no_claim=what the fence does with the table is held by the fence's
    tests, not here.
    """
    assert FENCED_TABLES[TABLE] == ("company_id", 1)
    assert {
        (TABLE, "association_id", "association"),
        (TABLE, "period_id", "ledger_period"),
    } <= SAME_COMPANY_REFERENCES
    for company in (two_companies.a, two_companies.b):
        set_company(company.id)
        (preparation,) = ClosePreparation.objects.all()
        assert preparation.company_id == company.id
        assert preparation.association_id == company.association_ids[1]
        assert preparation.period_id == _period(company.association_ids[1], "2025-02")
        assert preparation.period.status == "open"
        assert (preparation.number, preparation.outcome, preparation.reason) == (
            1,
            "needs_person",
            "not_tied",
        )
        assert (preparation.steps, preparation.sheet, preparation.figures_sha256) == (
            [],
            None,
            None,
        )


@pytest.mark.django_db
def test_the_table_refuses_changes(two_companies: TwoCompanies) -> None:
    """protects=what the agent made of a month cannot be changed or removed
    through the database;
    fails_when=an update, a delete or a truncate is accepted from the app
    role;
    no_claim=the owner role is tried in the tests below; it can still drop
    a trigger.
    """
    set_company(two_companies.a.id)
    assert run_sql("SELECT current_user") == [("homeagent_app",)]
    stored = _rows()
    assert len(stored) == 1
    for sql in (
        f"UPDATE {TABLE} SET outcome = 'prepared'",
        f"UPDATE {TABLE} SET reason = 'unplaced_line'",
        f"UPDATE {TABLE} SET number = 2",
        f"DELETE FROM {TABLE}",
        f"TRUNCATE {TABLE}",
    ):
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            run_sql(sql)
    with pytest.raises(ProgrammingError), transaction.atomic():
        ClosePreparation.objects.update(reason="unplaced_line")
    with pytest.raises(ProgrammingError), transaction.atomic():
        ClosePreparation.objects.all().delete()
    assert _rows() == stored
    granted = {
        str(privilege)
        for (privilege,) in run_sql(
            "SELECT privilege_type FROM information_schema.role_table_grants "
            "WHERE grantee = 'homeagent_app' AND table_name = %s",
            [TABLE],
        )
    }
    assert granted == {"SELECT", "INSERT"}


def _owner_row() -> UUID:
    """A company with one preparation, written through the owner alias,
    which the fixtures' uncommitted rows are invisible to."""
    set_company(OWNER_COMPANY, using="owner")
    run_sql(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Close Management')",
        [OWNER_COMPANY],
        "owner",
    )
    ((association_id,),) = run_sql(
        "INSERT INTO association (company_id, name, kind, state) "
        "VALUES (%s, 'Owner Association', 'hoa', 'TX') RETURNING id",
        [OWNER_COMPANY],
        "owner",
    )
    ((period_id,),) = run_sql(
        "INSERT INTO ledger_period (company_id, association_id, first_day, "
        "last_day) VALUES (%s, %s, DATE '2025-01-01', DATE '2025-01-31') "
        "RETURNING id",
        [OWNER_COMPANY, association_id],
        "owner",
    )
    return _insert(_needs_person(OWNER_COMPANY, association_id, period_id), "owner")


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_update_or_delete_a_preparation() -> None:
    """protects=what was prepared stays as it was written, whoever asks:
    the role that owns the table cannot rewrite or remove a preparation;
    fails_when=an `UPDATE` or a `DELETE` by the owner role is not refused
    by the table's trigger, or the row is other than it was;
    no_claim=the application's role is tried in the test before this one.
    """
    preparation_id = _owner_row()
    assert run_sql("SELECT current_user", using="owner") == [("homeagent_owner",)]
    stored = _rows("owner")
    assert len(stored) == 1
    for sql in (
        f"UPDATE {TABLE} SET reason = 'unplaced_line' WHERE id = %s",
        f"DELETE FROM {TABLE} WHERE id = %s",
    ):
        with (
            pytest.raises(ProgrammingError, match=f"{TABLE} is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, [preparation_id], "owner")
    assert _rows("owner") == stored


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_truncate_the_table() -> None:
    """protects=the preparations cannot be emptied in one statement, even
    by the role that owns the table;
    fails_when=a `TRUNCATE` by the owner role is not refused by the
    table's trigger, alone or when a truncate of the months reaches it;
    no_claim=no row is inserted here: a truncate in the transaction of an
    insert fails earlier, on pending trigger events.
    """
    for sql in (f"TRUNCATE {TABLE}", "TRUNCATE ledger_period CASCADE"):
        with (
            pytest.raises(
                (ProgrammingError, NotSupportedError), match="is append-only"
            ),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")


@pytest.mark.django_db
def test_the_table_keeps_each_outcome_to_its_fields(
    two_companies: TwoCompanies,
) -> None:
    """protects=a preparation's row is one the desk and the runner can
    read: a prepared month has its steps, its sheet and the sheet's hash
    and no reason, a month that needs a person has one of the four reasons
    and none of the three, and a month has one row to a number;
    fails_when=a second row of a month and a number, an outcome outside
    the two, a month of another association, a `prepared` row with no
    steps, no sheet or no hash, or a `needs_person` row with steps, a
    sheet, a hash or a reason outside the four is accepted;
    no_claim=rows written by raw SQL as the app role, for the fixture's
    company.
    """
    a = two_companies.a
    set_company(a.id)
    first, second = a.association_ids
    period = _period(first)
    stored = _rows()

    def needs(**columns: Any) -> dict[str, Any]:
        return _needs_person(a.id, first, period, **columns)

    def prepared(**columns: Any) -> dict[str, Any]:
        return _prepared(a.id, first, period, **columns)

    # A second row of the month and the number the fixture logged.
    _refused(
        "close_preparation_association_period_number_uniq",
        _needs_person(a.id, second, _period(second, "2025-02")),
    )
    # An outcome outside the two, in a row that breaks no other rule.
    _refused("close_preparation_outcome_check", needs(outcome="closed", reason=None))
    # A month of another association of the company.
    _refused(
        "close_preparation_period_id_same_association",
        _needs_person(a.id, first, _period(second, "2025-03")),
    )
    # A `prepared` row with no steps, no sheet or no hash.
    _refused("close_preparation_steps_check", prepared(steps="[]"))
    _refused("close_preparation_sheet_check", prepared(sheet=None))
    _refused("close_preparation_figures_sha256_check", prepared(figures_sha256=None))
    # A `needs_person` row with steps, a sheet or a hash.
    _refused("close_preparation_steps_check", needs(steps=json.dumps(STEPS)))
    _refused("close_preparation_sheet_check", needs(sheet=json.dumps(SHEET)))
    _refused("close_preparation_figures_sha256_check", needs(figures_sha256="a" * 64))
    # The reason: one of the four, exactly when the month needs a person.
    _refused("close_preparation_reason_check", needs(reason="no_statement"))
    _refused("close_preparation_reason_check", needs(reason="not_ended"))
    _refused("close_preparation_reason_of_outcome_check", needs(reason=None))
    _refused("close_preparation_reason_of_outcome_check", prepared(reason="not_tied"))
    # The steps are an array, the sheet an object, the hash a SHA-256, and
    # the number at least 1.
    _refused("close_preparation_steps_check", needs(steps="{}"))
    _refused("close_preparation_steps_check", needs(steps="null"))
    _refused("close_preparation_steps_check", prepared(steps=json.dumps(STEPS * 1_006)))
    _refused("close_preparation_sheet_check", prepared(sheet="[]"))
    _refused("close_preparation_sheet_check", prepared(sheet="null"))
    _refused("close_preparation_figures_sha256_check", prepared(figures_sha256="abc"))
    _refused(
        "close_preparation_figures_sha256_check", prepared(figures_sha256="G" * 64)
    )
    _refused("close_preparation_number_check", needs(number=0))
    with pytest.raises((IntegrityError, DataError)), transaction.atomic():
        _insert(needs(steps="not json"))
    assert _rows() == stored

    # What the rules allow goes in: each of the four reasons, a prepared
    # month, and a month a second and a third time under the next number.
    _insert(needs())
    _refused("close_preparation_association_period_number_uniq", prepared())
    _insert(prepared(number=2, steps=json.dumps(STEPS * 1_005)))
    for number, reason in enumerate(
        ("prior_year_open", "unplaced_line", "out_of_balance"), start=3
    ):
        _insert(needs(number=number, reason=reason))
    # The same number for another month of the association.
    _insert(_needs_person(a.id, first, _period(first, "2025-02")))
    assert len(_rows()) == len(stored) + 6


@pytest.mark.django_db
def test_a_row_of_another_company_is_refused_and_unseen(
    two_companies: TwoCompanies,
) -> None:
    """protects=a preparation belongs to one company: it cannot name
    another company's association or month, be written for another
    company, or be seen by one;
    fails_when=a row for company B, or one of A that points at B's
    association or month, is accepted while A is set, or A's desk shows a
    row of B;
    no_claim=the fence test covers the table with every other.
    """
    a, b = two_companies.a, two_companies.b
    set_company(a.id)
    stored = _rows()
    # A row of B, written while A is set.
    with (
        pytest.raises(ProgrammingError, match="row-level security"),
        transaction.atomic(),
    ):
        _insert(_needs_person(b.id, b.association_ids[0], _period_of(b)))
    # A row of A that names B's association, or B's month.
    _refused(
        "close_preparation_association_id_same_company",
        _needs_person(a.id, b.association_ids[0], _period(a.association_ids[0])),
    )
    _refused(
        "close_preparation_period_id_same_company",
        _needs_person(a.id, a.association_ids[0], _period_of(b)),
    )
    assert _rows() == stored
    # Each company sees its own row and no other.
    assert run_sql(f"SELECT company_id FROM {TABLE}") == [(a.id,)]
    set_company(b.id)
    assert list(ClosePreparation.objects.values_list("company_id", flat=True)) == [b.id]
    assert _desk(b, a.association_ids[1]).status_code == 404
    set_company(None)
    assert _rows() == []


def _period_of(company: CompanyData) -> UUID:
    """The January 2025 of a company's first association, read with that
    company set, and the company set back to what it was."""
    ((current,),) = run_sql("SELECT current_setting('app.company_id', true)")
    set_company(company.id)
    period_id = _period(company.association_ids[0])
    set_company(current or None)
    return period_id


def _desk(company: CompanyData, association_id: UUID) -> Any:
    """What the close desk's endpoint answers the company's admin for an
    association."""
    client = ApiClient()
    assert client.login(company.admin_email).status_code == 200
    return client.get(f"/api/associations/{association_id}/close-desk")
