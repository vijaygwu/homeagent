"""The migration that keeps the fifth runner's name from the staff
(criterion 17 of docs/specs/m4-7-2-photograph-reading.md):
`accounts/migrations/0004_inspection_agent_name.py`.

The first test brings the check on the folded column back to the third
migration's ten words, as the migration's own reverse does, writes staff
members who hold the name, and then does what the migration does going
forward. All of it is on the owner role's connection, inside the test's
transaction, which is rolled back: the fixtures' rows are not asked for,
since a second connection's read of `staff_user` would wait on the first
one's change of the table. The other tests are on the database as the
migration left it.

The migration itself, applied and taken back by `manage.py migrate` on a
database that holds the demo's world, is the builder's to show by hand:
docs/progress/m4-7-2-photograph-reading.md says what was seen.
"""

import importlib
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import IntegrityError, connections, transaction

from accounts.names import RUNNER_AGENT_NAMES, fold_name
from accounts.tests.test_staff_name import name_someone, stored
from actions.models import Agent
from actions.tests.world import World, build_world
from agents import inspection
from conftest import ApiClient, TwoCompanies
from tenancy.context import set_company

migration = importlib.import_module("accounts.migrations.0004_inspection_agent_name")

NAME = "Inspection agent"
FOLDED = "inspection agent"
FOLDED_CHECK = "staff_user_name_folded_check"


class _Editor:
    """What the migration's function asks of a schema editor: its
    connection."""

    connection = connections["owner"]


def _sql(sql: str, params: list[Any] | None = None) -> list[tuple[Any, ...]]:
    with connections["owner"].cursor() as cursor:
        cursor.execute(sql, params or [])
        return list(cursor.fetchall()) if cursor.description else []


def _company(name: str) -> UUID:
    """A company of the owner role's own, by raw SQL. The company's table
    is fenced for the owner role too, so the fence is set to the company
    that is written; `staff_user` is not."""
    company_id = uuid4()
    set_company(company_id, using="owner")
    _sql("INSERT INTO company (id, name) VALUES (%s, %s)", [company_id, name])
    return company_id


def _staff(company_id: UUID, name: str | None) -> UUID:
    """A staff member of a company, by raw SQL, with a name written
    around the command and its fold beside it, or with none."""
    ((staff_id,),) = _sql(
        "INSERT INTO staff_user (company_id, email, password, role, name, "
        "name_folded) VALUES (%s, %s, 'not a password', 'manager', %s, %s) "
        "RETURNING id",
        [
            company_id,
            f"owner-name-{uuid4().hex}@example.com",
            name,
            None if name is None else fold_name(name),
        ],
    )
    assert isinstance(staff_id, UUID)
    return staff_id


def _rows() -> dict[UUID, dict[str, Any]]:
    """Every row of `staff_user`, whole, as the owner role reads them, by
    the staff member's id, each as its columns by name."""
    with connections["owner"].cursor() as cursor:
        cursor.execute("SELECT * FROM staff_user ORDER BY id")
        names = [column.name for column in cursor.description]
        rows = [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]
    return {row["id"]: row for row in rows}


@pytest.mark.django_db(databases=["owner"])
def test_the_migration_takes_the_name_away_and_says_whose(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """protects=criterion 17: the migration is applied on a copy where a
    staff member is named "Inspection agent", in any case the check folds,
    and does not fail: it first takes that name away, both columns of the
    row, and says whose by the staff member's id and by no address or
    name; and on a copy where nobody holds the name it changes no row;
    fails_when=the name is left, so that the new check cannot be added;
    one column of the two is left; another staff member's row is changed;
    the output names an address or the name; a row is changed where nobody
    holds the name; or the check that is added lets the name back in;
    no_claim=the migration's function and its SQL run here by hand, on the
    owner role's connection, in a transaction that is rolled back; the
    migration as `manage.py migrate` applies it is shown by hand.
    """
    assert fold_name(NAME) == FOLDED == migration.FOLDED_NAME
    assert connections["owner"].in_atomic_block
    # The check as the third migration made it: ten words.
    _sql(migration.FOLDED_CHECK_REVERSE_SQL)
    companies = [_company(f"Owner Names Management {number}") for number in range(3)]
    # One holder for a company at most: the folded name is unique there.
    # Each is stored in the form `shape_name` gives, in another case.
    holders = [
        _staff(companies[0], "Inspection agent"),
        _staff(companies[1], "INSPECTION AGENT"),
        _staff(companies[2], "inspection Agent"),
    ]
    others = [
        _staff(companies[0], "Inspection Agents"),
        _staff(companies[1], "Dana Whitcombe"),
        _staff(companies[2], None),
    ]
    # The rows are written: nothing of them waits to be checked.
    _sql("SET CONSTRAINTS ALL IMMEDIATE")
    before = _rows()
    emails = [
        email
        for (email,) in _sql(
            "SELECT email FROM staff_user WHERE id = ANY(%s)", [holders + others]
        )
    ]

    # With a holder of the name the new check cannot be added.
    with pytest.raises(IntegrityError), transaction.atomic(using="owner"):
        _sql(migration.FOLDED_CHECK_SQL)

    # What the migration does, in its order.
    capsys.readouterr()
    migration.take_the_name_away(None, _Editor())
    said = capsys.readouterr().out
    _sql(migration.FOLDED_CHECK_SQL)

    after = _rows()
    assert set(after) == set(before)
    for staff_id in holders:
        ((name, folded),) = _sql(
            "SELECT name, name_folded FROM staff_user WHERE id = %s", [staff_id]
        )
        assert (name, folded) == (None, None)
    # Nothing else of any row moved: every other staff member's row is the
    # one it was, and a holder's differs in the two columns alone.
    changed = [staff_id for staff_id in before if after[staff_id] != before[staff_id]]
    assert sorted(changed) == sorted(holders)
    for staff_id in holders:
        differing = [
            column
            for column, was in before[staff_id].items()
            if was != after[staff_id][column]
        ]
        assert sorted(differing) == ["name", "name_folded"]

    # It says whose, by the id and by no address and no name.
    lines = said.splitlines()
    assert len(lines) == 3
    for holder, line in zip(sorted(str(one) for one in holders), lines, strict=True):
        assert line.startswith(
            f"accounts.0004: the name of staff member {holder} was taken away"
        )
    for text in (*emails, "Inspection agent", "INSPECTION AGENT", "inspection Agent"):
        assert text not in said
    # Nor the name in the form the folded column holds, in any case.
    assert FOLDED not in said.lower()
    assert "@" not in said

    # The check that stands now refuses the name around the command.
    for name in ("Inspection agent", "INSPECTION AGENT"):
        with (
            pytest.raises(IntegrityError) as refused,
            transaction.atomic(using="owner"),
        ):
            _sql(
                "UPDATE staff_user SET name = %s, name_folded = %s WHERE id = %s",
                [name, FOLDED, others[2]],
            )
        assert FOLDED_CHECK in str(refused.value)

    # Where nobody holds the name the migration changes no row and says
    # nothing.
    stand = _rows()
    migration.take_the_name_away(None, _Editor())
    assert capsys.readouterr().out == ""
    assert _rows() == stand
    # Taken back, the ten-word check stands again and no name comes back.
    migration.give_nothing_back(None, _Editor())
    _sql(migration.FOLDED_CHECK_REVERSE_SQL)
    assert _rows() == stand
    _sql(migration.FOLDED_CHECK_SQL)


@pytest.fixture
def world(two_companies: TwoCompanies) -> World:
    return build_world(two_companies.a)


@pytest.mark.django_db
def test_a_person_with_no_name_signs_in_and_sets_another(world: World) -> None:
    """protects=criterion 17: after the migration the person whose name
    was taken away reads by their email address, signs in, and can set
    another name; the runner's agent is the only actor of that label;
    fails_when=a row with no name cannot be updated under the new check,
    so that signing in fails; another name is refused; or a staff member
    can be given the runner's name, by the command or around it;
    no_claim=the person is one of the fixture's with no name, which is what
    the migration leaves; the taking away itself is the test above.
    """
    # The fifth of the runners' names: the sixth, the Owner reply agent's,
    # stands after it, with a migration and a test file of its own.
    assert RUNNER_AGENT_NAMES[4] == inspection.AGENT_NAME == NAME
    assert RUNNER_AGENT_NAMES.index(NAME) == 4
    manager = world.staff_ids["manager"]
    set_company(world.company.id)
    assert stored(manager) == (None, None)
    # Signing in updates the staff member's row, under the check.
    client = ApiClient()
    assert client.login(world.emails["manager"]).status_code == 200
    me = client.get("/api/me")
    assert me.status_code == 200
    # With no name the person reads by the address.
    assert me.json()["email"] == world.emails["manager"]
    assert me.json()["name"] is None
    set_company(world.company.id)
    assert name_someone(world.admin, manager, "Dana Whitcombe").outcome == "executed"
    assert stored(manager) == ("Dana Whitcombe", "dana whitcombe")
    # The runner's name is kept for its agent, whether or not it has run.
    for name in (NAME, "INSPECTION AGENT", "inspection  agent"):
        outcome = name_someone(world.admin, manager, name)
        assert (outcome.outcome, outcome.error_code) == (
            "rejected_invalid",
            "name_kept_for_agent",
        )
    assert stored(manager) == ("Dana Whitcombe", "dana whitcombe")
    assert not Agent.objects.filter(name=NAME).exists()


def test_the_migration_takes_the_name_away_before_it_makes_the_check() -> None:
    """protects=criterion 17: what `manage.py migrate` runs is what the
    test above runs by hand, in that order: first the name is taken away,
    then the check is made again with the eleventh word, so that a copy
    where a staff member holds the name is not refused by the new check;
    fails_when=the migration's operations are not exactly the function
    that takes the name away, with the function that gives nothing back
    as its reverse, and then the check's SQL with the ten-word check as
    its reverse; they stand in the other order; one is left out or a third
    is added; or the migration depends on another than the third;
    no_claim=the operations are read as the migration states them; that
    Django then runs them in one transaction, on a database that holds the
    demo's world, is shown by hand, and the progress file says what was
    seen.
    """
    stated = migration.Migration
    assert tuple(stated.dependencies) == (("accounts", "0003_staff_name"),)
    taking, checking = stated.operations
    assert type(taking).__name__ == "RunPython"
    assert taking.code is migration.take_the_name_away
    assert taking.reverse_code is migration.give_nothing_back
    assert type(checking).__name__ == "RunSQL"
    assert checking.sql is migration.FOLDED_CHECK_SQL
    assert checking.reverse_sql is migration.FOLDED_CHECK_REVERSE_SQL
    # The check that is made holds the fold of the name, and the one that
    # is put back does not.
    assert f"'{FOLDED}'" in migration.FOLDED_CHECK_SQL
    assert f"'{FOLDED}'" not in migration.FOLDED_CHECK_REVERSE_SQL
