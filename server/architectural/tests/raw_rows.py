"""Rows of the three tables of architectural requests written by raw SQL,
around the commands, for the tests of what the database itself holds, and
`one_of_each` for a test that asks a row of every fenced table: the tests'
fixture holds none of them.

Not a test module. Every name and text here is made up.
"""

from typing import Any
from uuid import UUID

from assistant.tests.raw_rows import a_login
from correspondence.tests.raw_rows import insert
from inspections.tests.raw_rows import a_staff_member

ARCHITECTURAL_TABLES = (
    "architectural_request",
    "architectural_decide_by",
    "architectural_decision",
)


def request_row(
    company_id: UUID,
    login_id: UUID,
    association_id: UUID,
    unit_id: UUID,
    /,
    **columns: Any,
) -> dict[str, Any]:
    return {
        "company_id": company_id,
        "portal_user_id": login_id,
        "association_id": association_id,
        "unit_id": unit_id,
        "kind": "fence",
        "text": "A cedar fence, five feet high, along the back.",
        "sent_on": "2025-03-10",
        **columns,
    }


def decide_by_row(
    company_id: UUID,
    request_id: UUID,
    association_id: UUID,
    staff_user_id: UUID,
    /,
    **columns: Any,
) -> dict[str, Any]:
    return {
        "company_id": company_id,
        "request_id": request_id,
        "association_id": association_id,
        "day": "2025-04-24",
        "staff_user_id": staff_user_id,
        **columns,
    }


def decision_row(
    company_id: UUID,
    request_id: UUID,
    association_id: UUID,
    staff_user_id: UUID,
    /,
    **columns: Any,
) -> dict[str, Any]:
    """A request a person closed without a decision, which names no
    document."""
    return {
        "company_id": company_id,
        "request_id": request_id,
        "association_id": association_id,
        "outcome": "closed",
        "text": "This change needs no approval.",
        "staff_user_id": staff_user_id,
        **columns,
    }


def one_of_each(
    company_id: UUID, association_id: UUID, unit_id: UUID, using: str = "default"
) -> dict[str, UUID]:
    """A request with a day to decide by and a record that closed it, for a
    company. The home is a home of the association, which the database
    holds."""
    staff = a_staff_member(company_id, using)
    request = insert(
        "architectural_request",
        request_row(company_id, a_login(company_id, using), association_id, unit_id),
        using,
    )
    return {
        "architectural_request": request,
        "architectural_decide_by": insert(
            "architectural_decide_by",
            decide_by_row(company_id, request, association_id, staff),
            using,
        ),
        "architectural_decision": insert(
            "architectural_decision",
            decision_row(company_id, request, association_id, staff),
            using,
        ),
    }
