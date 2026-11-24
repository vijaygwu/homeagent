"""The audit log is append-only, for the app role and for the owner role."""

from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import ProgrammingError, connection, connections, transaction

from actions.tests.world import World, audit_entry_of
from audit.models import AuditEntry
from conftest import run_command
from tenancy.context import set_company

OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000e1")


def _execute(sql: str, params: list[Any] | None = None, using: str = "default") -> int:
    """Run a statement and return how many rows it touched."""
    with connections[using].cursor() as cursor:
        cursor.execute(sql, params or [])
        return int(cursor.rowcount)


@pytest.mark.django_db
def test_audit_immutable_app_role(world: World) -> None:
    """protects=the server cannot alter the audit log;
    fails_when=update, delete or truncate succeeds as `homeagent_app`;
    no_claim=none beyond protects.
    """
    outcome = run_command(
        "create_vendor", world.valid_payload("create_vendor"), world.admin
    )
    entry = audit_entry_of(outcome)
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_user")
        assert cursor.fetchone() == ("homeagent_app",)
    count = AuditEntry.objects.count()

    attempts = {
        "UPDATE": (
            "UPDATE audit_entry SET outcome = 'failed' WHERE id = %s",
            [entry.id],
        ),
        "DELETE": ("DELETE FROM audit_entry WHERE id = %s", [entry.id]),
        "TRUNCATE": ("TRUNCATE audit_entry", []),
    }
    for statement, (sql, params) in attempts.items():
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            _execute(sql, params)
        assert AuditEntry.objects.count() == count, statement

    # The ORM is refused the same way.
    with pytest.raises(ProgrammingError), transaction.atomic():
        AuditEntry.objects.filter(pk=entry.id).update(command_name="rewritten")
    with pytest.raises(ProgrammingError), transaction.atomic():
        AuditEntry.objects.filter(pk=entry.id).delete()

    unchanged = AuditEntry.objects.get(pk=entry.id)
    assert (unchanged.outcome, unchanged.command_name, unchanged.payload) == (
        "executed",
        "create_vendor",
        entry.payload,
    )
    # The app role can still do the one thing it is for: append.
    assert (
        run_command(
            "create_vendor", world.valid_payload("create_vendor"), world.admin
        ).outcome
        == "executed"
    )
    assert AuditEntry.objects.count() == count + 1


@pytest.mark.django_db(databases=["default", "owner"])
def test_audit_immutable_owner_update_delete() -> None:
    """protects=the triggers stop the owner role too;
    fails_when=update, delete or truncate succeeds as `homeagent_owner`;
    no_claim=does not cover the owner or a superuser dropping the triggers.
    """
    # Everything here goes through the owner alias, which cannot see rows
    # the default connection has not committed, so the test makes its own.
    set_company(OWNER_COMPANY, using="owner")
    _execute(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Audit Management')",
        [OWNER_COMPANY],
        using="owner",
    )
    with connections["owner"].cursor() as cursor:
        cursor.execute("SELECT current_user")
        assert cursor.fetchone() == ("homeagent_owner",)
        cursor.execute(
            "INSERT INTO audit_entry (company_id, actor_type, command_name, "
            "payload, outcome, request_id) "
            "VALUES (%s, 'system', 'bootstrap_company', '{}', 'executed', %s) "
            "RETURNING id",
            [OWNER_COMPANY, uuid4()],
        )
        (entry_id,) = cursor.fetchone()

    attempts = {
        "UPDATE": "UPDATE audit_entry SET outcome = 'failed' WHERE id = %s",
        "DELETE": "DELETE FROM audit_entry WHERE id = %s",
    }
    for statement, sql in attempts.items():
        with (
            pytest.raises(ProgrammingError, match="audit_entry is append-only"),
            transaction.atomic(using="owner"),
        ):
            _execute(sql, [entry_id], using="owner")
        # The row is still there, as it was.
        with connections["owner"].cursor() as cursor:
            cursor.execute("SELECT outcome FROM audit_entry WHERE id = %s", [entry_id])
            assert cursor.fetchall() == [("executed",)], statement

    # The statements above did find the row: with nothing to touch they pass,
    # because a row-level trigger fires once per row.
    assert (
        _execute("DELETE FROM audit_entry WHERE id = %s", [uuid4()], using="owner") == 0
    )


@pytest.mark.django_db(databases=["default", "owner"])
def test_audit_immutable_owner_truncate() -> None:
    """protects=the triggers stop the owner role too;
    fails_when=update, delete or truncate succeeds as `homeagent_owner`;
    no_claim=does not cover the owner or a superuser dropping the triggers.
    """
    # No insert in this test: a TRUNCATE in the same transaction as an
    # insert fails earlier, on pending trigger events, and would prove
    # nothing about the trigger.
    with connections["owner"].cursor() as cursor:
        cursor.execute("SELECT current_user")
        assert cursor.fetchone() == ("homeagent_owner",)
    for sql in ("TRUNCATE audit_entry", "TRUNCATE audit_entry CASCADE"):
        with (
            pytest.raises(ProgrammingError, match="audit_entry is append-only"),
            transaction.atomic(using="owner"),
        ):
            _execute(sql, using="owner")


@pytest.mark.django_db
def test_audit_triggers_and_privileges_exist() -> None:
    """The two triggers are in place and enabled, and the app role holds
    INSERT and SELECT on audit_entry and nothing else."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT tgname, tgenabled FROM pg_trigger "
            "WHERE tgrelid = 'audit_entry'::regclass AND NOT tgisinternal "
            "ORDER BY tgname"
        )
        assert cursor.fetchall() == [
            ("audit_entry_immutable", "O"),
            ("audit_entry_no_truncate", "O"),
        ]
        cursor.execute(
            "SELECT privilege_type FROM information_schema.role_table_grants "
            "WHERE table_name = 'audit_entry' AND grantee = 'homeagent_app' "
            "ORDER BY privilege_type"
        )
        assert [row[0] for row in cursor.fetchall()] == ["INSERT", "SELECT"]
