"""The two bootstrap commands write outside the action layer, so they write
their own audit entry."""

from io import StringIO
from uuid import UUID

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection

from accounts.bootstrap import BootstrapError, create_staff
from audit.models import AuditEntry
from conftest import PASSWORD, TwoCompanies
from tenancy.context import set_company

# Unusual enough that it cannot appear in an entry by coincidence.
BOOTSTRAP_PASSWORD = "Zq7-bootstrap-secret-Vx93"


def _run(*args: str) -> str:
    out = StringIO()
    call_command(*args, stdout=out)
    return out.getvalue().strip()


def _entry_text(entry_id: UUID) -> str:
    """The whole audit row as the database holds it, as one string."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT row_to_json(audit_entry)::text FROM audit_entry WHERE id = %s",
            [entry_id],
        )
        (text,) = cursor.fetchone()
    return str(text)


@pytest.mark.django_db
def test_bootstrap_audit_has_no_password(monkeypatch: pytest.MonkeyPatch) -> None:
    """protects=passwords never reach the audit log;
    fails_when=the password string appears anywhere in the entry;
    no_claim=checks the two bootstrap commands.
    """
    monkeypatch.setenv("HA_STAFF_PASSWORD", BOOTSTRAP_PASSWORD)
    company_id = UUID(
        _run(
            "bootstrap_company",
            "--name",
            "Cedar Management",
            "--admin-email",
            "Admin@Cedar.Example.com",
        )
    )
    _run(
        "create_staff",
        "--company",
        str(company_id),
        "--email",
        "Books@Cedar.Example.com",
        "--role",
        "accountant",
    )

    set_company(company_id)
    company_entry, staff_entry = AuditEntry.objects.order_by("occurred_at", "id")
    assert (company_entry.command_name, company_entry.payload) == (
        "bootstrap_company",
        {"name": "Cedar Management", "admin_email": "admin@cedar.example.com"},
    )
    assert (staff_entry.command_name, staff_entry.payload) == (
        "create_staff",
        {"email": "books@cedar.example.com", "role": "accountant"},
    )
    for entry in (company_entry, staff_entry):
        assert (entry.outcome, entry.actor_type, entry.actor_id) == (
            "executed",
            "system",
            None,
        )
        assert (entry.company_id, entry.association_id) == (company_id, None)
        assert (entry.idempotency_key, entry.error_code, entry.error_detail) == (
            None,
            None,
            None,
        )
        # No key and no value holds the password, in any column.
        text = _entry_text(entry.id)
        assert BOOTSTRAP_PASSWORD not in text
        assert "password" not in text.lower()
        assert "argon2" not in text
    # Each call has its own request id.
    assert company_entry.request_id != staff_entry.request_id


@pytest.mark.django_db
def test_refused_bootstrap_writes_no_audit_entry(
    two_companies: TwoCompanies, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A bootstrap call that is refused leaves no entry behind, whether the
    command rolls back or the function is called directly."""
    a = two_companies.a
    set_company(a.id)
    before = AuditEntry.objects.count()

    with pytest.raises(BootstrapError):
        create_staff(a.id, two_companies.b.admin_email, "manager", PASSWORD)
    with pytest.raises(BootstrapError):
        create_staff(a.id, "new@alder.example.com", "manager", "short")
    monkeypatch.setenv("HA_STAFF_PASSWORD", PASSWORD)
    with pytest.raises(CommandError):
        _run(
            "bootstrap_company",
            "--name",
            "Copy Management",
            "--admin-email",
            a.admin_email,
        )

    set_company(a.id)
    assert AuditEntry.objects.count() == before
