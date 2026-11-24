"""The two bootstrap functions and the management commands that wrap them."""

from io import StringIO
from uuid import UUID

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection

from accounts.bootstrap import BootstrapError, create_company, create_staff
from accounts.models import Company, StaffUser
from conftest import PASSWORD, ApiClient, TwoCompanies
from tenancy.context import set_company

NEW_COMPANY = UUID("01960000-0000-7000-8000-0000000000c1")
SHORT = "Xk9!mQ2z"  # 8 characters


def _run(*args: str) -> str:
    out = StringIO()
    call_command(*args, stdout=out)
    return out.getvalue().strip()


def _rows_for(company_id: UUID) -> tuple[int, int]:
    """(companies, staff users) visible when fenced to `company_id`."""
    set_company(company_id)
    return Company.objects.count(), StaffUser.objects.count()


@pytest.mark.django_db
def test_bootstrap_company_command(monkeypatch: pytest.MonkeyPatch) -> None:
    """The command makes a company and an admin who can sign in, and prints
    the company id. The email is stored lowercase."""
    monkeypatch.setenv("HA_STAFF_PASSWORD", PASSWORD)
    printed = _run(
        "bootstrap_company",
        "--name",
        "Cedar Management",
        "--admin-email",
        "Admin@Cedar.Example.com",
    )
    company_id = UUID(printed)

    set_company(company_id)
    assert Company.objects.get().name == "Cedar Management"
    admin = StaffUser.objects.get()
    assert (admin.email, admin.role, admin.is_active) == (
        "admin@cedar.example.com",
        "admin",
        True,
    )
    assert admin.password.startswith("argon2")
    assert admin.company_id == company_id

    login = ApiClient().login("admin@cedar.example.com")
    assert login.status_code == 200
    assert login.json()["company"] == {
        "id": str(company_id),
        "name": "Cedar Management",
    }


@pytest.mark.django_db
def test_bootstrap_company_command_takes_company_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """--company-id fixes the new company's id instead of minting one."""
    monkeypatch.setenv("HA_STAFF_PASSWORD", PASSWORD)
    printed = _run(
        "bootstrap_company",
        "--name",
        "Cedar Management",
        "--admin-email",
        "admin@cedar.example.com",
        "--company-id",
        str(NEW_COMPANY),
    )
    assert printed == str(NEW_COMPANY)
    assert _rows_for(NEW_COMPANY) == (1, 1)


@pytest.mark.django_db
def test_create_staff_command(
    two_companies: TwoCompanies, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The command adds a user with the given role to the given company."""
    monkeypatch.setenv("HA_STAFF_PASSWORD", PASSWORD)
    a = two_companies.a
    printed = _run(
        "create_staff",
        "--company",
        str(a.id),
        "--email",
        "Books@Alder.Example.com",
        "--role",
        "accountant",
    )

    set_company(a.id)
    user = StaffUser.objects.get(pk=UUID(printed))
    assert (user.email, user.role, user.company_id) == (
        "books@alder.example.com",
        "accountant",
        a.id,
    )
    assert ApiClient().login("books@alder.example.com").json()["role"] == "accountant"


@pytest.mark.django_db
def test_bootstrap_company_rejects_short_password(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An 8-character password exits 1 and writes neither company nor user."""
    monkeypatch.setenv("HA_STAFF_PASSWORD", SHORT)
    with pytest.raises(CommandError, match="at least 12 characters") as error:
        _run(
            "bootstrap_company",
            "--name",
            "Cedar Management",
            "--admin-email",
            "admin@cedar.example.com",
            "--company-id",
            str(NEW_COMPANY),
        )
    assert error.value.returncode == 1
    assert _rows_for(NEW_COMPANY) == (0, 0)
    assert _lookup("admin@cedar.example.com") == []


@pytest.mark.django_db
def test_bootstrap_company_rejects_email_in_use(
    two_companies: TwoCompanies, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An email another company already uses exits 1; the company row that
    was inserted before the admin is taken back out."""
    monkeypatch.setenv("HA_STAFF_PASSWORD", PASSWORD)
    with pytest.raises(CommandError, match="email already in use") as error:
        _run(
            "bootstrap_company",
            "--name",
            "Cedar Management",
            "--admin-email",
            two_companies.a.admin_email.upper(),
            "--company-id",
            str(NEW_COMPANY),
        )
    assert error.value.returncode == 1
    assert _rows_for(NEW_COMPANY) == (0, 0)
    assert _lookup(two_companies.a.admin_email) == [
        (two_companies.a.admin_id, two_companies.a.id)
    ]


@pytest.mark.django_db
def test_create_staff_rejects_short_password(
    two_companies: TwoCompanies, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An 8-character password exits 1 and writes no user."""
    monkeypatch.setenv("HA_STAFF_PASSWORD", SHORT)
    a = two_companies.a
    with pytest.raises(CommandError, match="at least 12 characters") as error:
        _run(
            "create_staff",
            "--company",
            str(a.id),
            "--email",
            "new@alder.example.com",
            "--role",
            "manager",
        )
    assert error.value.returncode == 1
    assert _rows_for(a.id) == (1, 1)
    assert _lookup("new@alder.example.com") == []


@pytest.mark.django_db
def test_create_staff_rejects_email_in_use(
    two_companies: TwoCompanies, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An email used by another company is invisible through the fence, yet
    is still refused, with exit 1 and no user written."""
    monkeypatch.setenv("HA_STAFF_PASSWORD", PASSWORD)
    a, b = two_companies.a, two_companies.b
    with pytest.raises(CommandError, match="email already in use") as error:
        _run(
            "create_staff",
            "--company",
            str(a.id),
            "--email",
            b.admin_email,
            "--role",
            "manager",
        )
    assert error.value.returncode == 1
    assert _rows_for(a.id) == (1, 1)
    assert _rows_for(b.id) == (1, 1)
    assert _lookup(b.admin_email) == [(b.admin_id, b.id)]


@pytest.mark.django_db
def test_create_staff_command_rejects_unknown_role(two_companies: TwoCompanies) -> None:
    """A role outside the four is refused by the command line itself."""
    with pytest.raises(CommandError, match="invalid choice"):
        _run(
            "create_staff",
            "--company",
            str(two_companies.a.id),
            "--email",
            "new@alder.example.com",
            "--role",
            "owner",
        )


@pytest.mark.django_db
def test_bootstrap_functions_report_reasons(two_companies: TwoCompanies) -> None:
    """Called directly, the functions raise BootstrapError with the reason."""
    a = two_companies.a
    with pytest.raises(BootstrapError) as short:
        create_staff(a.id, "new@alder.example.com", "manager", SHORT)
    assert "at least 12 characters" in short.value.reason

    with pytest.raises(BootstrapError) as taken:
        create_company("Cedar Management", a.admin_email, PASSWORD)
    assert taken.value.reason == "email already in use"

    company_id, admin_id = create_company(
        "Cedar Management", "admin@cedar.example.com", PASSWORD
    )
    assert _lookup("admin@cedar.example.com") == [(admin_id, company_id)]


def test_bootstrap_functions_need_a_transaction() -> None:
    """Outside a transaction both functions raise before touching the database."""
    assert not connection.in_atomic_block
    with pytest.raises(RuntimeError, match="inside a transaction"):
        create_company("Cedar Management", "admin@cedar.example.com", PASSWORD)
    with pytest.raises(RuntimeError, match="inside a transaction"):
        create_staff(NEW_COMPANY, "new@cedar.example.com", "manager", PASSWORD)


def _lookup(email: str) -> list[tuple[UUID, UUID]]:
    """Who holds `email`, in any company, through the staff_lookup function."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT id, company_id FROM staff_lookup(%s)", [email])
        return list(cursor.fetchall())
