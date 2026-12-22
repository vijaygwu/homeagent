"""Rows of the four tables of architectural requests written by raw SQL,
around the commands, for the tests of what the database itself holds, and
`one_of_each` for a test that asks a row of every fenced table: the tests'
fixture holds none of them.

Not a test module. Every name and text here is made up.
"""

import json
from typing import Any
from uuid import UUID

from assistant.tests.raw_rows import a_login, an_agent
from correspondence.tests.raw_rows import insert
from inspections.tests.raw_rows import a_staff_member

ARCHITECTURAL_TABLES = (
    "architectural_request",
    "architectural_decide_by",
    "architectural_decision",
    "architectural_reading",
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


def reading_row(
    company_id: UUID,
    request_id: UUID,
    association_id: UUID,
    agent_id: UUID,
    /,
    **columns: Any,
) -> dict[str, Any]:
    """A request nothing was read for, since the agent was off."""
    return {
        "company_id": company_id,
        "request_id": request_id,
        "association_id": association_id,
        "agent_id": agent_id,
        "outcome": "needs_person",
        "disposition": "level_off",
        "asked": "[]",
        "given_read": False,
        "missing": "[]",
        "dropped": "[]",
        "sections_sent": 0,
        "model": "stand-in",
        "prompt_version": "stand-in",
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
        **columns,
    }


def source_text(
    quotation: str = "The association decides within 30 days.", **changed: Any
) -> str:
    """A source as a reading keeps it, as the text of its JSON."""
    return json.dumps(
        {
            "document_id": "01960000-0000-7000-8000-0000000000d1",
            "section_number": "7.2",
            "quotation": quotation,
            **changed,
        }
    )


def found_columns(**changed: Any) -> dict[str, Any]:
    """The columns of a request that was read, for which every part was
    found: 30 days, counted from the day before 2025-03-10."""
    return {
        "outcome": "read",
        "disposition": "usable",
        "limit_source": source_text(),
        "limit_days": 30,
        "day": "2025-04-08",
        "silence_source": source_text("It then counts as approved."),
        "silence_means": "approved",
        "asked": f'[{{"source": {source_text("Name the colors.")}, "things": ["colors"]}}]',
        "given_read": True,
        "missing": '["colors"]',
        "upkeep_source": source_text("The owner maintains the fence."),
        "upkeep_who": "owner",
        "sections_sent": 3,
        **changed,
    }


def one_of_each(
    company_id: UUID, association_id: UUID, unit_id: UUID, using: str = "default"
) -> dict[str, UUID]:
    """A request with a day to decide by, a record that closed it and a
    reading that needs a person, for a company. The home is a home of the association, which the database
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
        "architectural_reading": insert(
            "architectural_reading",
            reading_row(
                company_id, request, association_id, an_agent(company_id, using)
            ),
            using,
        ),
    }
