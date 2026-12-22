"""Rows of the two tables of docs/specs/v3-insurance-required.md written by
raw SQL, around the commands, for the tests of what the database itself
holds, and `one_of_each` for a test that asks a row of every fenced table:
the tests' fixture holds none of them.

Not a test module. Every name here is made up.
"""

from typing import Any
from uuid import UUID

from vendorportal.tests.raw_rows import a_vendor, insert
from vendors.tests.support import LEAST_EACH, LEAST_TOTAL, insert_certificate

INSURANCE_TABLES = ("liability_requirement", "vendor_insurance_detail")


def requirement_row(company_id: UUID, /, **columns: Any) -> dict[str, Any]:
    """A certificate from every vendor, of at least the two amounts."""
    return {
        "company_id": company_id,
        "certificate_required": True,
        "least_each_cents": LEAST_EACH,
        "least_total_cents": LEAST_TOTAL,
        "recorded_by_type": "system",
        "recorded_by_id": None,
        **columns,
    }


def detail_row(
    company_id: UUID, certificate_id: UUID, /, **columns: Any
) -> dict[str, Any]:
    """What stands on a certificate, with one other named as insured."""
    return {
        "company_id": company_id,
        "certificate_id": certificate_id,
        "begins_on": "2024-06-01",
        "each_occurrence_cents": LEAST_EACH,
        "total_cents": LEAST_TOTAL,
        "insured_name": "Made-up Roofing LLC",
        "also_insured": ["A Made-up Association"],
        "recorded_by_type": "system",
        "recorded_by_id": None,
        **columns,
    }


def insert_requirement(
    company_id: UUID, /, using: str = "default", **columns: Any
) -> UUID:
    return insert(
        "liability_requirement", requirement_row(company_id, **columns), using
    )


def insert_detail(
    company_id: UUID, certificate_id: UUID, /, using: str = "default", **columns: Any
) -> UUID:
    return insert(
        "vendor_insurance_detail",
        detail_row(company_id, certificate_id, **columns),
        using,
    )


def one_of_each(company_id: UUID, using: str = "default") -> dict[str, UUID]:
    """A requirement of a company, and a certificate of its vendor with what
    stands on it. The certificate is written here, so that it has no detail
    yet."""
    certificate_id = insert_certificate(
        company_id, a_vendor(company_id, using), using=using
    )
    return {
        "liability_requirement": insert_requirement(company_id, using=using),
        "vendor_insurance_detail": insert_detail(
            company_id, certificate_id, using=using
        ),
    }
