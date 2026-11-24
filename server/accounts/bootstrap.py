"""The only code that creates companies and staff users.

The two management commands, the test fixtures and the synthetic-world
loader all call these functions.
"""

import getpass
import os
from typing import Any
from uuid import UUID, uuid4

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction

from accounts.models import Company, StaffUser
from audit.models import AuditEntry
from tenancy.context import set_company


class BootstrapError(Exception):
    """A company or staff user could not be created; `reason` says why."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def read_password() -> str:
    """The password for a new staff user: HA_STAFF_PASSWORD, or a prompt."""
    return os.environ.get("HA_STAFF_PASSWORD") or getpass.getpass("Password: ")


def create_company(
    name: str, admin_email: str, password: str, company_id: UUID | None = None
) -> tuple[UUID, UUID]:
    """Insert a company and its first admin. Returns (company_id, admin_user_id)."""
    _require_transaction()
    email = _normalize_email(admin_email)
    _check_password(password, email)
    if company_id is None:
        with connection.cursor() as cursor:
            cursor.execute("SELECT uuidv7()")
            (company_id,) = cursor.fetchone()
    set_company(company_id)
    # Nested, so a refused admin takes the company row back out with it.
    with transaction.atomic():
        Company.objects.create(id=company_id, name=name)
        admin_id = _insert_staff(company_id, email, "admin", password)
    _audit(company_id, "bootstrap_company", {"name": name, "admin_email": email})
    return company_id, admin_id


def create_staff(company_id: UUID, email: str, role: str, password: str) -> UUID:
    """Insert a staff user into an existing company. Returns the user's id."""
    _require_transaction()
    email = _normalize_email(email)
    _check_password(password, email)
    set_company(company_id)
    staff_id = _insert_staff(company_id, email, role, password)
    _audit(company_id, "create_staff", {"email": email, "role": role})
    return staff_id


def _audit(company_id: UUID, command_name: str, payload: dict[str, Any]) -> None:
    """Record a bootstrap call in the audit log, in the caller's transaction.

    These two functions write outside the action layer by design, so they
    write their own entry. The payload never holds the password.
    """
    AuditEntry.objects.create(
        company_id=company_id,
        actor_type="system",
        actor_id=None,
        command_name=command_name,
        payload=payload,
        outcome="executed",
        request_id=uuid4(),
    )


def _require_transaction() -> None:
    if not connection.in_atomic_block:
        raise RuntimeError("bootstrap functions must be called inside a transaction")


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _check_password(password: str, email: str) -> None:
    try:
        validate_password(password, user=StaffUser(email=email))
    except ValidationError as exc:
        raise BootstrapError(" ".join(exc.messages)) from exc


def _insert_staff(company_id: UUID, email: str, role: str, password: str) -> UUID:
    user = StaffUser(company_id=company_id, email=email, role=role)
    user.set_password(password)
    # An email used by another company is invisible through the fence, so the
    # check is the insert itself.
    try:
        with transaction.atomic():
            user.save(force_insert=True)
    except IntegrityError as exc:
        constraint = getattr(
            getattr(exc.__cause__, "diag", None), "constraint_name", None
        )
        if constraint == "staff_user_email_uniq":
            raise BootstrapError("email already in use") from exc
        raise
    user_id: UUID = user.id
    return user_id
