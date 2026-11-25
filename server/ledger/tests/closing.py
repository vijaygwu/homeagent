"""Test support for the close of a month: the command as a test calls it,
what a close stored, stored balances written by raw SQL, and a thread that
runs one call in a transaction of its own.

Not a test module.
"""

import threading
from collections.abc import Callable
from typing import Any
from uuid import UUID

from django.db import connection, transaction

from actions.actor import Actor
from actions.tests.world import World
from conftest import executed
from ledger.models import Period, PeriodBalance
from ledger.tests.books import Books, new_books, run_sql
from ledger.tests.documents import bill, invoice, pay

# One account's stored figures: (opening, debits, credits, closing).
Figures = tuple[int, int, int, int]
ZEROS: Figures = (0, 0, 0, 0)

# Long enough for a thread that is not blocked to have finished many times
# over: a command takes a few milliseconds.
STILL_BLOCKED_AFTER = 1.0
GIVE_UP_AFTER = 30.0
# A call that must not be blocked is given this long to finish.
DONE_WITHIN = 10.0


def close_payload(association_id: UUID, period: str = "2025-01") -> dict[str, Any]:
    return {"association_id": str(association_id), "period": period}


def close(
    actor: Actor, association_id: UUID, period: str = "2025-01"
) -> dict[str, Any]:
    """Run close_period, which must succeed, and return its result."""
    return executed("close_period", close_payload(association_id, period), actor)


def stored_balances(period_id: UUID) -> dict[str, Figures]:
    """The balances a close stored for a period, by account role."""
    return {
        role: (opening, debits, credits, closing)
        for role, opening, debits, credits, closing in PeriodBalance.objects.filter(
            period_id=period_id
        ).values_list(
            "account__role",
            "opening_cents",
            "debit_cents",
            "credit_cents",
            "closing_cents",
        )
    }


def with_zeros(figures: dict[str, Figures], roles: Any) -> dict[str, Figures]:
    """`figures`, with every other role of `roles` at zero throughout."""
    return {role: figures.get(role, ZEROS) for role in roles}


def period_rows(association_id: UUID) -> list[tuple[Any, ...]]:
    """Every period of an association, as stored."""
    return list(
        Period.objects.filter(association_id=association_id)
        .order_by("first_day")
        .values_list()
    )


def insert_balance(
    company_id: UUID,
    association_id: UUID,
    period_id: UUID,
    account_id: UUID,
    figures: Figures = ZEROS,
    using: str = "default",
) -> UUID:
    """Insert a period_balance row by raw SQL."""
    ((row_id,),) = run_sql(
        "INSERT INTO period_balance (company_id, association_id, period_id, "
        "account_id, opening_cents, debit_cents, credit_cents, closing_cents) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
        [company_id, association_id, period_id, account_id, *figures],
        using,
    )
    assert isinstance(row_id, UUID)
    return row_id


def january_books(world: World) -> tuple[Books, UUID]:
    """A new association whose January holds an opening entry, an assessment
    with a reserve share, the payment that settles it and an invoice, and
    whose February holds one more assessment. Returns its books and the
    unit."""
    books = new_books(world.admin, operating=100_000, reserve=200_000)
    unit_id = world.fresh_unit(books.association_id)
    bill(world.admin, unit_id, "2025-01", "2025-01-01", 30_000, 6_000)
    pay(world.admin, unit_id, "2025-01-10", 30_000)
    invoice(
        world.admin,
        books,
        world.company.vendor_id,
        "expense_landscaping",
        "2025-01-20",
        4_000,
    )
    # Dated after the month: no part of January's figures.
    bill(world.admin, unit_id, "2025-02", "2025-02-01", 30_000, 6_000)
    return books, unit_id


# January of `january_books`, account by account, as (opening, debits,
# credits, closing), written out by hand. The opening entry is dated January
# 1, so it is among the month's debits and credits and every opening is zero.
JANUARY: dict[str, Figures] = {
    "operating_cash": (0, 130_000, 0, 130_000),
    "assessments_receivable": (0, 30_000, 30_000, 0),
    "operating_payable": (0, 0, 4_000, -4_000),
    "due_to_reserve": (0, 0, 6_000, -6_000),
    "operating_fund_balance": (0, 0, 100_000, -100_000),
    "operating_assessment_revenue": (0, 0, 24_000, -24_000),
    "expense_landscaping": (0, 4_000, 0, 4_000),
    "reserve_cash": (0, 200_000, 0, 200_000),
    "due_from_operating": (0, 6_000, 0, 6_000),
    "reserve_fund_balance": (0, 0, 200_000, -200_000),
    "reserve_assessment_revenue": (0, 0, 6_000, -6_000),
}


# --- Calls that overlap -------------------------------------------------------


def in_own_transaction(call: Callable[[], Any], out: dict[str, Any]) -> None:
    """Thread body: run one call in its own transaction, on the thread's own
    connection, and keep what it returned or raised."""
    try:
        with transaction.atomic():
            out["result"] = call()
    except BaseException as exc:  # reported by the test, not swallowed
        out["error"] = exc
        raise
    finally:
        connection.close()


def thread_for(
    name: str, call: Callable[[], Any], out: dict[str, Any]
) -> threading.Thread:
    """A thread named `thread-<name>` that runs `call` in its own transaction
    and keeps what came of it in `out`."""
    return threading.Thread(
        target=in_own_transaction, args=(call, out), name=f"thread-{name}"
    )


def held_for(
    thread_name: str,
    real: Callable[..., Any],
    reached: threading.Event,
    release: threading.Event,
) -> Callable[..., Any]:
    """`real`, except that the thread named `thread-<thread_name>` stops just
    before it: it sets `reached` and waits for `release`. Every other thread
    goes straight through."""

    def held(*args: Any, **kwargs: Any) -> Any:
        if threading.current_thread().name == f"thread-{thread_name}":
            reached.set()
            assert release.wait(GIVE_UP_AFTER), f"{thread_name} was never released"
        return real(*args, **kwargs)

    return held
