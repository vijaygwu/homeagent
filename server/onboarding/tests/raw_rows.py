"""Rows of the three tables of an association's rule sheet written by raw
SQL, around the commands, for the tests of what the database itself holds,
and `one_of_each` for a test that asks a row of every fenced table: the
tests' fixture holds none of them.

Not a test module. Every name and text here is made up.
"""

import json
from typing import Any
from uuid import UUID

from assistant.tests.raw_rows import an_agent
from correspondence.tests.raw_rows import insert
from inspections.tests.raw_rows import a_staff_member

SHEET_TABLES = ("sheet_request", "sheet_reading", "association_rule")


def sheet_request_row(
    company_id: UUID,
    association_id: UUID,
    staff_user_id: UUID,
    document_ids: list[UUID],
    /,
    **columns: Any,
) -> dict[str, Any]:
    return {
        "company_id": company_id,
        "association_id": association_id,
        "staff_user_id": staff_user_id,
        "document_ids": json.dumps([str(one) for one in document_ids]),
        "model": "stand-in",
        "prompt_version": "stand-in",
        **columns,
    }


def sheet_reading_row(
    company_id: UUID,
    request_id: UUID,
    association_id: UUID,
    agent_id: UUID,
    /,
    **columns: Any,
) -> dict[str, Any]:
    """A request whose documents were read, with nothing found."""
    return {
        "company_id": company_id,
        "request_id": request_id,
        "association_id": association_id,
        "agent_id": agent_id,
        "outcome": "read",
        "disposition": "usable",
        "stood": "[]",
        "dropped": "[]",
        "other": "[]",
        "proposals": "{}",
        "model": "stand-in",
        "prompt_version": "stand-in",
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
        **columns,
    }


def association_rule_row(
    company_id: UUID, association_id: UUID, staff_user_id: UUID, /, **columns: Any
) -> dict[str, Any]:
    """A late fee of $50.00 that a person typed, with no sentence."""
    return {
        "company_id": company_id,
        "association_id": association_id,
        "rule": "late_fee",
        "kind": "cents",
        "number": 5_000,
        "staff_user_id": staff_user_id,
        **columns,
    }


def one_of_each(
    company_id: UUID, association_id: UUID, document_id: UUID, using: str = "default"
) -> dict[str, UUID]:
    """A request to read one document, its reading, which found nothing, and
    a rule a person recorded by hand, for a company. The document is one of
    the association's."""
    staff = a_staff_member(company_id, using)
    request = insert(
        "sheet_request",
        sheet_request_row(company_id, association_id, staff, [document_id]),
        using,
    )
    return {
        "sheet_request": request,
        "sheet_reading": insert(
            "sheet_reading",
            sheet_reading_row(
                company_id, request, association_id, an_agent(company_id, using)
            ),
            using,
        ),
        "association_rule": insert(
            "association_rule",
            association_rule_row(company_id, association_id, staff),
            using,
        ),
    }
