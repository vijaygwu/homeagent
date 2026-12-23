"""Test support for reserve plans: payloads, books of a few homes whose
closed month the tests write out by hand, the calls as a test makes them,
and what is stored.

Not a test module. Every name and amount here is made up.
"""

import json
from typing import Any
from uuid import UUID, uuid4

from actions.actor import Actor
from actions.tests.world import World
from conftest import ApiClient, executed
from ledger.models import Period
from ledger.tests.banking import transfer
from ledger.tests.books import Books, books_of, new_books, run_sql
from ledger.tests.closing import close
from ledger.tests.documents import bill, invoice
from reserves.models import ReservePlan
from tenancy.models import Association, Unit

SAVE = "save_reserve_plan"


# --- What is sent -------------------------------------------------------------


def component(
    name: str = "Roof", cost_cents: int = 500_000, due_year: int = 2028, **changes: Any
) -> dict[str, Any]:
    """A thing to be replaced, its cost in dollars of 2025 and from no
    source."""
    return {
        "name": name,
        "cost_cents": cost_cents,
        "cost_year": 2025,
        "due_year": due_year,
        "every_years": None,
        "document_id": None,
        "section_number": None,
        "source_gives_cost_year": None,
        **changes,
    }


def sourced(document_id: UUID, number: str = "2", **changes: Any) -> dict[str, Any]:
    """A thing whose cost was read in a section."""
    return component(
        **{
            "document_id": str(document_id),
            "section_number": number,
            "source_gives_cost_year": False,
            **changes,
        }
    )


def work_out_body(period: str = "2025-01", **changes: Any) -> dict[str, Any]:
    """What the reading that works a plan out is sent: no association and no
    name."""
    return {
        "period": period,
        "last_year": 2032,
        "floor_cents": 50_000,
        "contribution_yearly_cents": 200_000,
        "contribution_change_bps": 200,
        "interest_bps": 150,
        "cost_change_bps": 300,
        "components": [component()],
        "question": 0,
        "raise_dues": None,
        "special_assessment": None,
        "wait": None,
        **changes,
    }


# One of each option, the first two as the least that does it.
OPTIONS: dict[str, Any] = {
    "raise_dues": {"from_year": 2026, "yearly_cents": None},
    "special_assessment": {
        "year": 2027,
        "amount_cents": None,
        "document_id": None,
        "section_number": None,
    },
    "wait": {"until_year": 2030, "added_cents": 25_000},
}


def save_payload(
    association_id: UUID, period: str = "2025-01", **changes: Any
) -> dict[str, Any]:
    """What `save_reserve_plan` is sent."""
    return {
        "association_id": str(association_id),
        "name": "A made-up plan",
        **work_out_body(period, **changes),
    }


# --- The calls ------------------------------------------------------------------


def save(actor: Actor, association_id: UUID, **changes: Any) -> ReservePlan:
    """Save a plan, which must succeed, and return it as stored."""
    result = executed(SAVE, save_payload(association_id, **changes), actor)
    assert set(result) == {"reserve_plan_id", "version"}
    plan = ReservePlan.objects.get(pk=result["reserve_plan_id"])
    assert plan.version == result["version"]
    return plan


def start_url(association_id: UUID) -> str:
    return f"/api/associations/{association_id}/reserve-plan-start"


def plans_url(association_id: UUID) -> str:
    return f"/api/associations/{association_id}/reserve-plans"


def work_out_url(association_id: UUID) -> str:
    return f"{plans_url(association_id)}/work-out"


def read_start(
    client: ApiClient, association_id: UUID, period: str | None = None
) -> dict[str, Any]:
    response = client.get(
        start_url(association_id), None if period is None else {"period": period}
    )
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert list(body) == ["closed", "start", "budget", "years"]
    return body


def work_out(client: ApiClient, association_id: UUID, **changes: Any) -> dict[str, Any]:
    response = client.post(work_out_url(association_id), work_out_body(**changes))
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert list(body) == ["plan", "sources"]
    return body


def read_plan(client: ApiClient, plan_id: UUID) -> dict[str, Any]:
    response = client.get(f"/api/reserve-plans/{plan_id}")
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    return body


# --- What is stored ----------------------------------------------------------------


def plan_rows() -> list[tuple[Any, ...]]:
    """Every plan of the company that is set, its content as the text the
    database holds."""
    return run_sql(
        "SELECT id, created_at, company_id, association_id, period_id, version, "
        "name, content_version, content::text, made_by_type, made_by_id "
        "FROM reserve_plan ORDER BY id"
    )


def as_text(value: Any) -> str:
    """A value as JSON with its keys in their order: two that differ in
    anything differ in this."""
    return json.dumps(value)


def in_key_order(value: Any) -> str:
    """The same whatever the order of the keys, which `jsonb` does not
    keep."""
    return json.dumps(value, sort_keys=True)


# --- Books ------------------------------------------------------------------------


def homes(association_id: UUID, count: int) -> list[UUID]:
    """That many new homes, in the order of their labels, in one
    statement."""
    company_id = Association.objects.values_list("company_id", flat=True).get(
        pk=association_id
    )
    before = Unit.objects.filter(association_id=association_id).count()
    made = Unit.objects.bulk_create(
        Unit(
            company_id=company_id,
            association_id=association_id,
            label=f"R-{before + number:04d}",
            street=f"{before + number} Reserve Way",
            city="Springfield",
            postal_code="00000",
        )
        for number in range(1, count + 1)
    )
    return [unit.id for unit in made]


def bill_all(
    actor: Actor,
    unit_ids: list[UUID],
    label: str,
    due_date: str,
    amount_cents: int,
    reserve_cents: int = 0,
) -> None:
    for unit_id in unit_ids:
        bill(actor, unit_id, label, due_date, amount_cents, reserve_cents)


def closed_books(world: World, count: int = 2) -> tuple[Books, list[UUID]]:
    """An association whose January 2025 is closed. It opened with 200,000
    cents in the reserve fund; each home was billed 30,000 for January, of
    them 6,000 for reserves; and a roofer's invoice of 4,000 is unpaid. With
    two homes the fund then holds 208,000: 200,000 in cash, plus 12,000 the
    operating fund owes it, less the 4,000."""
    books = new_books(world.admin, operating=100_000, reserve=200_000)
    unit_ids = homes(books.association_id, count)
    bill_all(world.admin, unit_ids, "2025-01", "2025-01-01", 30_000, 6_000)
    invoice(
        world.admin,
        books,
        world.company.vendor_id,
        "expense_roofing",
        "2025-01-20",
        4_000,
    )
    close(world.admin, books.association_id, "2025-01")
    return books_of(books.association_id), unit_ids


def february(world: World, books: Books, unit_ids: list[UUID]) -> None:
    """February 2025 of the same books, posted and closed: each home billed
    as before, and 5,000 of what the operating fund owes moved across."""
    bill_all(world.admin, unit_ids, "2025-02", "2025-02-01", 30_000, 6_000)
    transfer(world.admin, books, "2025-02-10", 5_000)
    close(world.admin, books.association_id, "2025-02")


def close_through(actor: Actor, association_id: UUID, last: str) -> None:
    """Close every open month of 2025 through `last`, in order."""
    for first_day in (
        Period.objects.filter(association_id=association_id, status="open")
        .order_by("first_day")
        .values_list("first_day", flat=True)
    ):
        month = first_day.isoformat()[:7]
        if month > last:
            return
        close(actor, association_id, month)


def nowhere() -> UUID:
    """An id no row has."""
    return uuid4()
