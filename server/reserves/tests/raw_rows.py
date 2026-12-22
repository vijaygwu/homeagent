"""Rows of `reserve_plan` written by raw SQL, around the command, for the
tests of what the database itself holds, and `one_of_each` for a test that
asks a row of every fenced table: the tests' fixture holds none.

Not a test module. Every name here is made up.
"""

from typing import Any
from uuid import UUID

from ledger.tests.books import run_sql


def insert_plan(
    company_id: UUID,
    association_id: UUID,
    period_id: UUID,
    version: int = 1,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    """Insert one plan and return its id. `columns` overrides any column."""
    row: dict[str, Any] = {
        "company_id": company_id,
        "association_id": association_id,
        "period_id": period_id,
        "version": version,
        "name": "Written by raw SQL",
        "content_version": 1,
        "content": "{}",
        "made_by_type": "system",
        "made_by_id": None,
        **columns,
    }
    names = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    ((plan_id,),) = run_sql(
        f"INSERT INTO reserve_plan ({names}) VALUES ({marks}) RETURNING id",
        list(row.values()),
        using,
    )
    assert isinstance(plan_id, UUID)
    return plan_id


def one_of_each(company_id: UUID, using: str = "default") -> dict[str, UUID]:
    """A plan of the company, from the first month it has closed. The
    company must be set and must have a closed month, as the fixture's
    two have."""
    ((association_id, period_id),) = run_sql(
        "SELECT association_id, id FROM ledger_period "
        "WHERE company_id = %s AND status = 'closed' ORDER BY id LIMIT 1",
        [company_id],
        using,
    )
    return {
        "reserve_plan": insert_plan(company_id, association_id, period_id, using=using)
    }
