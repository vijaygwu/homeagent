"""Shared test setup.

Tests run as the app role against homeagent_test, which scripts/test_db.sh
rebuilds as the owner role before every run. Each test runs in a transaction
that is rolled back, except test_real_commit_flow.
"""

import datetime
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import pytest
from django.conf import settings
from django.test import Client

from accounts.bootstrap import create_company
from tenancy.context import set_company
from tenancy.models import (
    Association,
    BoardSeat,
    Ownership,
    Person,
    Residency,
    StaffAssignment,
    Unit,
    Vendor,
)

# Synthetic. Long enough and unusual enough to pass the password validators.
PASSWORD = "synthetic-staff-pass-2026"


@pytest.fixture(scope="session")
def django_db_setup() -> None:
    """Create nothing: the database already exists, built by the owner role."""
    name = settings.DATABASES["default"]["NAME"]
    if name != "homeagent_test":
        raise RuntimeError(
            f"tests must run against homeagent_test, not {name!r}; use `make test`"
        )


class ApiClient:
    """The Django test client with CSRF checks enforced, as a browser sees them."""

    def __init__(self) -> None:
        self.client = Client(enforce_csrf_checks=True)

    def csrf_token(self) -> str:
        """The current csrftoken cookie, fetched from the API if absent."""
        if "csrftoken" not in self.client.cookies:
            response = self.client.get("/api/auth/csrf")
            assert response.status_code == 204
        return self.client.cookies["csrftoken"].value

    def get(self, path: str, query: dict[str, Any] | None = None) -> Any:
        return self.client.get(path, query or {})

    def post(self, path: str, body: Any = None, csrf: bool = True) -> Any:
        headers = {"X-CSRFToken": self.csrf_token()} if csrf else {}
        return self.client.post(
            path,
            data="" if body is None else body,
            content_type="application/json",
            headers=headers,
        )

    def login(self, email: str, password: str = PASSWORD) -> Any:
        return self.post("/api/auth/login", {"email": email, "password": password})


@pytest.fixture
def api_client() -> ApiClient:
    """A fresh client with no cookies."""
    return ApiClient()


@dataclass(frozen=True)
class CompanyData:
    """What the two_companies fixture made for one company."""

    id: UUID
    name: str
    admin_id: UUID
    admin_email: str
    association_ids: tuple[UUID, UUID]
    unit_ids: tuple[UUID, UUID]
    person_ids: tuple[UUID, UUID]
    vendor_id: UUID


@dataclass(frozen=True)
class TwoCompanies:
    a: CompanyData
    b: CompanyData


def _build_company(name: str, admin_email: str, prefix: str) -> CompanyData:
    company_id, admin_id = create_company(name, admin_email, PASSWORD)
    set_company(company_id)
    association_ids: list[UUID] = []
    unit_ids: list[UUID] = []
    person_ids: list[UUID] = []
    start = datetime.date(2024, 1, 1)
    for number, (kind, state) in enumerate([("hoa", "TX"), ("condo", "FL")], start=1):
        association = Association.objects.create(
            company_id=company_id,
            name=f"{prefix} Association {number}",
            kind=kind,
            state=state,
        )
        unit = Unit.objects.create(
            company_id=company_id,
            association=association,
            label=f"{number}01",
            street=f"{number}01 {prefix} Way",
            city="Springfield",
            postal_code="00000",
        )
        person = Person.objects.create(
            company_id=company_id, full_name=f"{prefix} Resident {number}"
        )
        Ownership.objects.create(
            company_id=company_id, unit=unit, person=person, start_date=start
        )
        Residency.objects.create(
            company_id=company_id, unit=unit, person=person, start_date=start
        )
        BoardSeat.objects.create(
            company_id=company_id,
            association=association,
            person=person,
            title="president",
            start_date=start,
        )
        StaffAssignment.objects.create(
            company_id=company_id, association=association, staff_user_id=admin_id
        )
        association_ids.append(association.id)
        unit_ids.append(unit.id)
        person_ids.append(person.id)
    vendor = Vendor.objects.create(
        company_id=company_id, name=f"{prefix} Landscaping", trade="landscaping"
    )
    return CompanyData(
        id=company_id,
        name=name,
        admin_id=admin_id,
        admin_email=admin_email,
        association_ids=(association_ids[0], association_ids[1]),
        unit_ids=(unit_ids[0], unit_ids[1]),
        person_ids=(person_ids[0], person_ids[1]),
        vendor_id=vendor.id,
    )


@pytest.fixture
def two_companies(db: None) -> TwoCompanies:
    """Two companies, each with rows in every fenced table.

    Per company: 2 associations, 2 units, 2 persons, 1 vendor, and one
    ownership, residency, board seat and staff assignment per association.
    Child 1 has no action layer, so this writes through the ORM. The company
    setting is left empty, as it is at the start of a request.
    """
    a = _build_company("Alder Management", "admin@alder.example.com", "Alder")
    b = _build_company("Birch Management", "admin@birch.example.com", "Birch")
    set_company(None)
    return TwoCompanies(a=a, b=b)
