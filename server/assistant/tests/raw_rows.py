"""Rows of the two tables of owners' questions written by raw SQL, around
the commands, for the tests of what the database itself holds, and
`one_of_each` for a test that asks a row of every fenced table: the tests'
fixture holds none of either.

Not a test module. Every name and text here is made up.
"""

from typing import Any
from uuid import UUID

from correspondence.tests.raw_rows import insert
from correspondence.tests.support import run_sql
from inspections.tests.raw_rows import a_staff_member

ASSISTANT_TABLES = ("owner_question", "owner_question_handling")


def a_login(company_id: UUID, using: str = "default") -> UUID:
    """The owner's login of the company with the lowest id, or, where the
    company has none, one with no password written here for a person of
    its own."""
    found = run_sql(
        "SELECT id FROM portal_user WHERE company_id = %s ORDER BY id LIMIT 1",
        [company_id],
        using,
    )
    if found:
        login_id: UUID = found[0][0]
        return login_id
    person = insert(
        "person", {"company_id": company_id, "full_name": "A Made-up Owner"}, using
    )
    return insert(
        "portal_user",
        {"company_id": company_id, "person_id": person, "password": "!"},
        using,
    )


def question_row(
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
        "asked_on": "2025-03-10",
        "text": "May I keep a second cat?",
        **columns,
    }


def handling_row(
    company_id: UUID, question_id: UUID, staff_user_id: UUID, /, **columns: Any
) -> dict[str, Any]:
    """A question a person replied to."""
    return {
        "company_id": company_id,
        "question_id": question_id,
        "kind": "replied",
        "reply": "Yes, two cats are allowed.",
        "staff_user_id": staff_user_id,
        **columns,
    }


def one_of_each(
    company_id: UUID, association_id: UUID, unit_id: UUID, using: str = "default"
) -> dict[str, UUID]:
    """A question and the handling that finished it, for a company. The
    home is a home of the association, which the database holds."""
    question = insert(
        "owner_question",
        question_row(company_id, a_login(company_id, using), association_id, unit_id),
        using,
    )
    handling = insert(
        "owner_question_handling",
        handling_row(company_id, question, a_staff_member(company_id, using)),
        using,
    )
    return {"owner_question": question, "owner_question_handling": handling}
