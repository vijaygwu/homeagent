"""The reserve plans' one table in the database itself (criteria 14 and 17
of docs/specs/f1-reserve-fund-planner.md), with rows written by raw SQL,
around the command. Every test is rolled back.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import IntegrityError, ProgrammingError, models, transaction

from actions.tests.world import World
from conftest import TwoCompanies
from ledger.tests.books import Books, books_of, run_sql
from ledger.tests.closing import close
from reserves.models import ReservePlan
from reserves.tests.raw_rows import insert_plan, one_of_each
from reserves.tests.support import closed_books, plan_rows
from tenancy.context import set_company
from tenancy.tests.test_fence import FENCED_TABLES

# Rows the owner-role test makes for itself: the owner alias cannot see what
# the default connection has not committed.
OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000f1")
NEEDS_A_CLOSED_PERIOD = "reserve_plan needs a closed period"


def _insert(
    books: Books, version: int = 1, month: str = "2025-01", **cols: Any
) -> UUID:
    return insert_plan(
        books.company_id,
        books.association_id,
        cols.pop("period_id", books.periods[month].id),
        version,
        **cols,
    )


def _refused(constraint: str, books: Books, version: int = 1, **columns: Any) -> None:
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        _insert(books, version, **columns)
    diag = getattr(error.value.__cause__, "diag", None)
    assert getattr(diag, "constraint_name", None) == constraint, columns


@pytest.mark.django_db
def test_the_table_refuses_a_change_and_a_row_outside_the_rules(world: World) -> None:
    """protects=a saved plan cannot be changed or damaged by the application
    (criterion 17);
    fails_when=an update, a delete, a truncate or a row outside the rules is
    accepted, or a row inside them is refused;
    no_claim=the owner role can still drop a trigger.
    """
    books, _ = closed_books(world)
    plan_id = _insert(books)
    stored = plan_rows()
    assert [row[0] for row in stored] == [plan_id]
    for sql in (
        "UPDATE reserve_plan SET name = 'Rewritten'",
        "UPDATE reserve_plan SET content = '{\"a\": 1}'::jsonb",
        "UPDATE reserve_plan SET version = 2",
        "DELETE FROM reserve_plan",
        "TRUNCATE reserve_plan",
        "TRUNCATE reserve_plan CASCADE",
    ):
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            run_sql(sql)
    with pytest.raises(ProgrammingError), transaction.atomic():
        ReservePlan.objects.update(name="Rewritten")
    with pytest.raises(ProgrammingError), transaction.atomic():
        ReservePlan.objects.all().delete()
    assert plan_rows() == stored

    # Each row below differs from one that is accepted in one thing.
    _refused("reserve_plan_association_version_uniq", books, 1, name="Another")
    for version in (0, -1):
        _refused("reserve_plan_version_check", books, version)
    for name in ("", "x" * 101):
        _refused("reserve_plan_name_check", books, 2, name=name)
    _insert(books, 2, name="x")
    _insert(books, 3, name="x" * 100)
    for content_version in (0, 2):
        _refused(
            "reserve_plan_content_version_check",
            books,
            4,
            content_version=content_version,
        )
    for content in ("[]", '"text"', "5", "null"):
        _refused("reserve_plan_content_check", books, 4, content=content)
    admin_id = world.staff_ids["admin"]
    _refused(
        "reserve_plan_made_by_type_check",
        books,
        4,
        made_by_type="board",
        made_by_id=admin_id,
    )
    _refused("reserve_plan_made_by_id_check", books, 4, made_by_id=admin_id)
    for kind in ("staff", "agent"):
        _refused("reserve_plan_made_by_id_check", books, 4, made_by_type=kind)
    _insert(books, 4, made_by_type="staff", made_by_id=admin_id)
    _insert(books, 5, made_by_type="agent", made_by_id=world.company.agent_id)
    # A closed month of another association of the same company.
    other = books_of(world.company.association_ids[1])
    assert other.periods["2025-01"].status == "closed"
    _refused(
        "reserve_plan_period_id_same_association",
        books,
        6,
        period_id=other.periods["2025-01"].id,
    )
    # Another association has its own version 1.
    _insert(other)


@pytest.mark.django_db
def test_a_plan_waits_for_its_month_to_close(world: World) -> None:
    """protects=a plan starts from a closed month, by the database's own
    rule (criterion 14);
    fails_when=a row for an open month or for no month is accepted, or the
    same row is refused once the month is closed;
    no_claim=that a closed month never opens again is the ledger's rule.
    """
    books, _ = closed_books(world)
    for period_id in (books.periods["2025-02"].id, uuid4()):
        with (
            pytest.raises(ProgrammingError, match=NEEDS_A_CLOSED_PERIOD),
            transaction.atomic(),
        ):
            _insert(books, period_id=period_id)
    assert plan_rows() == []
    close(world.admin, books.association_id, "2025-02")
    _insert(books, month="2025-02")


def _owner_plan() -> UUID:
    """A company with an association, a closed and an open month and one
    plan, written through the owner alias."""
    set_company(OWNER_COMPANY, using="owner")

    def one(sql: str, params: list[Any]) -> UUID:
        ((value,),) = run_sql(sql, params, using="owner")
        assert isinstance(value, UUID)
        return value

    run_sql(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Reserve Management')",
        [OWNER_COMPANY],
        using="owner",
    )
    association_id = one(
        "INSERT INTO association (company_id, name, kind, state) "
        "VALUES (%s, 'Owner Reserve Association', 'hoa', 'TX') RETURNING id",
        [OWNER_COMPANY],
    )
    closed_id, open_id = (
        one(
            "INSERT INTO ledger_period (company_id, association_id, first_day, "
            "last_day, status) VALUES (%s, %s, %s, %s, %s) RETURNING id",
            [OWNER_COMPANY, association_id, first_day, last_day, status],
        )
        for first_day, last_day, status in (
            ("2025-01-01", "2025-01-31", "closed"),
            ("2025-02-01", "2025-02-28", "open"),
        )
    )
    # The owner role, too, is refused a plan from the open month.
    with (
        pytest.raises(ProgrammingError, match=NEEDS_A_CLOSED_PERIOD),
        transaction.atomic(using="owner"),
    ):
        insert_plan(OWNER_COMPANY, association_id, open_id, using="owner")
    return insert_plan(OWNER_COMPANY, association_id, closed_id, using="owner")


@pytest.mark.django_db(databases=["default", "owner"])
def test_the_owner_role_cannot_change_a_plan() -> None:
    """protects=a saved plan is unchanged for every role, and no role writes
    one from an open month (criteria 14 and 17);
    fails_when=the owner role, which holds every privilege, updates or
    deletes a plan, or writes one from an open month;
    no_claim=the owner role can still drop a trigger.
    """
    plan_id = _owner_plan()
    assert run_sql("SELECT current_user", using="owner") == [("homeagent_owner",)]
    stored = run_sql("SELECT * FROM reserve_plan ORDER BY id", using="owner")
    assert len(stored) == 1
    for sql in (
        "UPDATE reserve_plan SET name = 'Rewritten' WHERE id = %s",
        "UPDATE reserve_plan SET association_id = association_id WHERE id = %s",
        "DELETE FROM reserve_plan WHERE id = %s",
    ):
        with (
            pytest.raises(ProgrammingError, match="reserve_plan is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, [plan_id], using="owner")
    # The statements did find a row: with nothing to touch they pass.
    assert run_sql("DELETE FROM reserve_plan WHERE id = %s", [uuid4()], "owner") == []
    assert run_sql("SELECT * FROM reserve_plan ORDER BY id", using="owner") == stored


@pytest.mark.django_db(databases=["default", "owner"])
def test_the_owner_role_cannot_truncate_the_table() -> None:
    """protects=no role empties the table at once (criterion 17);
    fails_when=a truncate of the table, or of the months with all that
    names them, is carried out;
    no_claim=dropping the table.
    """
    # No insert in this test: a truncate is refused before the trigger where
    # the transaction holds rows whose checks are still to come.
    for sql in (
        "TRUNCATE reserve_plan",
        "TRUNCATE reserve_plan CASCADE",
        "TRUNCATE reserve_plan RESTART IDENTITY",
    ):
        with (
            pytest.raises(ProgrammingError, match="reserve_plan is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")
    with (
        pytest.raises(ProgrammingError, match="is append-only"),
        transaction.atomic(using="owner"),
    ):
        run_sql("TRUNCATE ledger_period CASCADE", using="owner")


@pytest.mark.django_db
def test_the_triggers_the_privileges_and_the_keys() -> None:
    """protects=what holds the table is there and is on (criterion 17);
    fails_when=a trigger is missing or disabled, the app role holds more
    than SELECT and INSERT, a key is missing, or a reference is not PROTECT;
    no_claim=what each does is held by the tests above.
    """
    assert run_sql(
        "SELECT tgname, tgenabled, p.proname FROM pg_trigger t "
        "JOIN pg_proc p ON p.oid = t.tgfoid "
        "WHERE tgrelid = 'reserve_plan'::regclass AND NOT tgisinternal ORDER BY 1"
    ) == [
        ("reserve_plan_immutable", "O", "ledger_append_only"),
        ("reserve_plan_no_truncate", "O", "ledger_append_only"),
        ("reserve_plan_period_closed", "O", "reserve_plan_period_closed"),
    ]
    assert run_sql(
        "SELECT privilege_type FROM information_schema.role_table_grants "
        "WHERE table_name = 'reserve_plan' AND grantee = 'homeagent_app' ORDER BY 1"
    ) == [("INSERT",), ("SELECT",)]
    assert run_sql(
        "SELECT conname FROM pg_constraint "
        "WHERE conrelid = 'reserve_plan'::regclass AND contype = 'u' ORDER BY 1"
    ) == [("reserve_plan_association_version_uniq",), ("reserve_plan_company_id_uniq",)]
    for name in ("company", "association", "period"):
        field = ReservePlan._meta.get_field(name)
        assert isinstance(field, models.ForeignKey), name
        assert field.remote_field.on_delete is models.PROTECT, name


@pytest.mark.django_db
def test_the_table_is_fenced(two_companies: TwoCompanies) -> None:
    """protects=a company reads and writes its own plans alone
    (criteria 17 and 24);
    fails_when=a plan of another company is read, or a row that names
    another company, its association or its month is accepted;
    no_claim=the readings, which test_readings.py holds.
    """
    assert "reserve_plan" in FENCED_TABLES
    a, b = two_companies.a, two_companies.b
    made = {}
    for company in (a, b):
        set_company(company.id)
        made[company.id] = one_of_each(company.id)["reserve_plan"]
    for company, other in ((a, b), (b, a)):
        set_company(company.id)
        assert run_sql("SELECT id, company_id FROM reserve_plan") == [
            (made[company.id], company.id)
        ]
        assert not ReservePlan.objects.filter(pk=made[other.id]).exists()
    set_company(None)
    assert run_sql("SELECT 1 FROM reserve_plan") == []

    set_company(b.id)
    theirs = books_of(b.association_ids[1])
    set_company(a.id)
    mine = books_of(a.association_ids[1])
    with (
        pytest.raises(ProgrammingError, match="row-level security"),
        transaction.atomic(),
    ):
        _insert(mine, 2, company_id=b.id)
    # Another company's month is not visible, so it is no closed month.
    with (
        pytest.raises(ProgrammingError, match=NEEDS_A_CLOSED_PERIOD),
        transaction.atomic(),
    ):
        _insert(mine, 2, period_id=theirs.periods["2025-01"].id)
    _refused(
        "reserve_plan_association_id_same_company",
        mine,
        2,
        association_id=b.association_ids[1],
    )
    # The same row with A's own association is accepted.
    _insert(mine, 2)
