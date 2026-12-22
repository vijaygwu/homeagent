"""Rows of the five tables of owners' questions written by raw SQL, around
the commands, for the tests of what the database itself holds, and
`one_of_each` for a test that asks a row of every fenced table: the tests'
fixture holds none of them.

Not a test module. Every name and text here is made up.
"""

import json
from typing import Any
from uuid import UUID

from correspondence.tests.raw_rows import insert
from correspondence.tests.support import run_sql
from inspections.tests.raw_rows import a_staff_member

ASSISTANT_TABLES = (
    "owner_question",
    "owner_question_handling",
    "assistant_answer",
    "assistant_reading",
    "person_asked",
)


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


def answer_row(
    company_id: UUID, question_id: UUID, staff_user_id: UUID, /, **columns: Any
) -> dict[str, Any]:
    """An answer of one group of figures, which a person approved."""
    return {
        "company_id": company_id,
        "question_id": question_id,
        "parts": json.dumps(
            [
                {
                    "kind": "figures",
                    "group": "balance",
                    "figures": [
                        {"name": "owed", "text": "Amount owed", "value": "$0.00"},
                        {
                            "name": "paid_ahead",
                            "text": "Amount paid ahead",
                            "value": "$0.00",
                        },
                    ],
                }
            ]
        ),
        "as_of": "2025-03-11",
        "staff_user_id": staff_user_id,
        **columns,
    }


def an_agent(company_id: UUID, using: str = "default") -> UUID:
    """The company's agent of the lowest id, or one written here."""
    found = run_sql(
        "SELECT id FROM agent WHERE company_id = %s ORDER BY id LIMIT 1",
        [company_id],
        using,
    )
    if found:
        agent_id: UUID = found[0][0]
        return agent_id
    return insert("agent", {"company_id": company_id, "name": "A Raw Agent"}, using)


def reading_row(
    company_id: UUID, question_id: UUID, agent_id: UUID, /, **columns: Any
) -> dict[str, Any]:
    """A question the assistant found nothing for, which a person has."""
    return {
        "company_id": company_id,
        "question_id": question_id,
        "agent_id": agent_id,
        "outcome": "needs_person",
        "disposition": "nothing_picked",
        "codes": '["not_answered"]',
        "left_out": "[]",
        "sections_sent": 0,
        "model": "stand-in",
        "prompt_version": "v1",
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
        **columns,
    }


def one_of_each(
    company_id: UUID, association_id: UUID, unit_id: UUID, using: str = "default"
) -> dict[str, UUID]:
    """A question with a row of each of the four tables beside it, for a
    company: read, answered, sent to a person and finished. The home is a
    home of the association, which the database holds."""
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
    answer = insert(
        "assistant_answer",
        answer_row(company_id, question, a_staff_member(company_id, using)),
        using,
    )
    reading = insert(
        "assistant_reading",
        reading_row(company_id, question, an_agent(company_id, using)),
        using,
    )
    person = insert(
        "person_asked", {"company_id": company_id, "question_id": question}, using
    )
    return {
        "owner_question": question,
        "owner_question_handling": handling,
        "assistant_answer": answer,
        "assistant_reading": reading,
        "person_asked": person,
    }
