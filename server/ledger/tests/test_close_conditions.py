"""What stops a close, in one place (CD-1 of
docs/specs/m4-5-1-close-desk.md): `close_conditions` gives the conditions
in the handler's order and works out none after the one it was last asked
for; what `close_period` refuses with is the first condition that does not
hold; and the handler and the close desk read the one function."""

import datetime
from collections.abc import Iterator
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import World
from conftest import executed, run_command
from ledger.commands import close_period
from ledger.commands.close_period import CloseCondition, close_conditions
from ledger.models import BankLine, Period
from ledger.tests.banking import (
    import_statement,
    match_statement,
    open_account,
    reconcile,
    record_item,
    two_months,
)
from ledger.tests.books import books_of, new_books, set_up_payload
from ledger.tests.closing import close, close_payload, january_books
from tenancy.context import set_company

ORDER = ["earlier_period_open", "prior_year_open", "not_tied"]


def _period(association_id: UUID, month: str = "2025-01") -> Period:
    return Period.objects.get(association_id=association_id, first_day=f"{month}-01")


def _first_failing(association_id: UUID, month: str) -> CloseCondition:
    """The first condition of a month's close that does not hold."""
    return next(
        condition
        for condition in close_conditions(_period(association_id, month))
        if not condition.holds
    )


def _refusal(world: World, association_id: UUID, month: str) -> tuple[str, str]:
    """The code and the detail `close_period` refuses a month with."""
    outcome = run_command(
        "close_period", close_payload(association_id, month), world.admin
    )
    assert outcome.outcome == "rejected_invalid", outcome
    assert outcome.error_code is not None and outcome.detail is not None
    return outcome.error_code, outcome.detail


def _as_refused(condition: CloseCondition) -> tuple[str, str]:
    """A condition as the close refuses with it: a condition with no detail
    of its own is refused with its code as the detail."""
    return condition.code, condition.detail or condition.code


@pytest.mark.django_db
def test_the_conditions_in_the_handlers_order_and_no_further_than_asked(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the close reads no more than it did when its four checks
    stood in the handler: a condition is worked out only when it is asked
    for, in the handler's order;
    fails_when=the conditions come in another order, one is worked out
    before the one before it was taken, or the bank accounts are not in the
    order of their cash accounts' codes;
    no_claim=books with a bank account behind each cash account, opened
    here in the other order.
    """
    books = new_books(world.admin, operating=10_000, reserve=20_000)
    # Opened in the other order than they are listed in.
    reserve = open_account(world.admin, books, "reserve_cash", 20_000)
    operating = open_account(world.admin, books, "operating_cash", 10_000)
    period = _period(books.association_id)

    asked: list[tuple[UUID, datetime.date]] = []
    real = close_period.first_problem

    def noted(association_id: UUID, as_of: datetime.date) -> str | None:
        asked.append((association_id, as_of))
        return real(association_id, as_of)

    monkeypatch.setattr(close_period, "first_problem", noted)

    def tables(queries: CaptureQueriesContext) -> str:
        return " ".join(query["sql"] for query in queries.captured_queries)

    conditions: Iterator[CloseCondition] = close_conditions(period)
    # Nothing is read until the first is asked for.
    with CaptureQueriesContext(connection) as queries:
        first = next(conditions)
    assert (first.code, first.holds, first.detail) == (
        "earlier_period_open",
        True,
        None,
    )
    assert "ledger_period" in tables(queries)
    assert "ledger_fiscal_year_close" not in tables(queries)
    assert asked == []
    with CaptureQueriesContext(connection) as queries:
        second = next(conditions)
    assert (second.code, second.holds, second.detail) == ("prior_year_open", True, None)
    # The books are not looked at before the third is asked for, and no
    # bank account before the fourth.
    assert asked == []
    assert "bank_account" not in tables(queries)
    with CaptureQueriesContext(connection) as queries:
        third = next(conditions)
    assert (third.code, third.holds, third.detail) == ("not_tied", True, None)
    assert asked == [(books.association_id, datetime.date(2025, 1, 31))]
    assert "bank_reconciliation" not in tables(queries)
    with CaptureQueriesContext(connection) as queries:
        fourth = next(conditions)
    assert tables(queries).count('FROM "bank_reconciliation"') == 1
    with CaptureQueriesContext(connection) as queries:
        fifth = next(conditions)
    assert tables(queries).count('FROM "bank_reconciliation"') == 1
    assert next(conditions, None) is None
    assert asked == [(books.association_id, datetime.date(2025, 1, 31))]

    # One `not_reconciled` for each bank account, the operating account
    # first, each with its account.
    assert [
        (one.code, one.holds, one.detail, one.bank_account_id, one.bank_account_name)
        for one in (fourth, fifth)
    ] == [
        (
            "not_reconciled",
            False,
            "Bank account behind operating_cash",
            operating,
            "Bank account behind operating_cash",
        ),
        (
            "not_reconciled",
            False,
            "Bank account behind reserve_cash",
            reserve,
            "Bank account behind reserve_cash",
        ),
    ]
    assert [one.bank_account_id for one in (first, second, third)] == [None] * 3
    # Asked for all at once, the same five.
    assert [one.code for one in close_conditions(period)] == [
        *ORDER,
        "not_reconciled",
        "not_reconciled",
    ]


@pytest.mark.django_db
def test_the_close_refuses_with_the_first_condition_that_does_not_hold(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=what a month's close is refused with is what the desk shows
    as the first thing that stops it: the same code and the same detail,
    and of two the earlier;
    fails_when=for a month with an earlier month open, a first month whose
    year before is open, books that do not tie, an account with no
    reconciliation, or two of these at once, the first condition that does
    not hold is not the code and detail `close_period` refuses with; or a
    month of an association with no bank account, whose conditions all
    hold, does not close;
    no_claim=the books that do not tie are stood in for by a check that
    reports a problem, as the close's own tests do.
    """
    admin = world.admin

    # An earlier month is open. It has two: the bank account has no
    # reconciliation of February either, and the earlier one is given.
    months = two_months(world)
    association_id = months.books.association_id
    failing = _first_failing(association_id, "2025-02")
    assert (failing.code, failing.detail) == ("earlier_period_open", None)
    assert _refusal(world, association_id, "2025-02") == (
        "earlier_period_open",
        "earlier_period_open",
    )
    assert [
        (one.code, one.holds) for one in close_conditions(_period(association_id))
    ] == [(code, True) for code in ORDER] + [("not_reconciled", False)]

    # An account with no reconciliation: the detail is its name.
    failing = _first_failing(association_id, "2025-01")
    assert (failing.code, failing.detail, failing.bank_account_id) == (
        "not_reconciled",
        "Bank account behind operating_cash",
        months.bank_account_id,
    )
    assert _refusal(world, association_id, "2025-01") == _as_refused(failing)

    # Books that do not tie, in the same month: the earlier of the two,
    # with the first problem cut to 200 characters.
    with monkeypatch.context() as patch:
        patch.setattr(
            close_period, "CHECKS", (lambda *args: ["p" * 250, "a second problem"],)
        )
        failing = _first_failing(association_id, "2025-01")
        assert (failing.code, failing.detail) == ("not_tied", "p" * 200)
        assert _refusal(world, association_id, "2025-01") == ("not_tied", "p" * 200)
        # And with an earlier month open as well, that comes first.
        assert _refusal(world, association_id, "2025-02") == (
            "earlier_period_open",
            "earlier_period_open",
        )

    # Reconciled, the month closes; every condition holds.
    match_statement(admin, months.january)
    record_item(admin, _line(months.january, 3))
    reconcile(admin, months.january)
    assert all(one.holds for one in close_conditions(_period(association_id)))
    close(admin, association_id, "2025-01")

    # A first month of a fiscal year whose year before is open: a year
    # from February, whose January is closed. Its bank account has no
    # statement of February either, and the year comes first.
    association = UUID(
        executed(
            "create_association",
            {
                "name": f"Conditions From February {world.number()}",
                "kind": "hoa",
                "state": "TX",
                "fiscal_year_start_month": 2,
            },
            admin,
        )["association_id"]
    )
    executed("set_up_ledger", set_up_payload(association, "2025-01", 5_000), admin)
    account = open_account(admin, books_of(association), "operating_cash", 5_000)
    january = import_statement(admin, account, "2025-01", 5_000, [])
    reconcile(admin, january)
    close(admin, association, "2025-01")
    failing = _first_failing(association, "2025-02")
    assert (failing.code, failing.detail) == ("prior_year_open", None)
    assert _refusal(world, association, "2025-02") == (
        "prior_year_open",
        "prior_year_open",
    )
    assert [
        (one.code, one.holds)
        for one in close_conditions(_period(association, "2025-02"))
    ] == [
        ("earlier_period_open", True),
        ("prior_year_open", False),
        ("not_tied", True),
        ("not_reconciled", False),
    ]

    # An association with no bank account: three conditions, which hold,
    # and the month closes.
    books, _ = january_books(world)
    assert [
        (one.code, one.holds, one.detail)
        for one in close_conditions(_period(books.association_id))
    ] == [(code, True, None) for code in ORDER]
    close(admin, books.association_id, "2025-01")


def _line(statement_id: UUID, line_no: int) -> UUID:
    line_id: UUID = BankLine.objects.values_list("id", flat=True).get(
        statement_id=statement_id, line_no=line_no
    )
    return line_id


@pytest.mark.django_db
def test_the_handler_and_the_desk_read_the_one_function(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the close and the close desk cannot come to say two things
    of one month: both ask `close_conditions`, through the module;
    fails_when=with `close_conditions` replaced by one made-up condition
    that does not hold, `close_period` closes the month or refuses with
    anything else, or the desk's endpoint lists anything but that
    condition;
    no_claim=the stand-in is put in the module's own name, as the tests of
    `first_problem` and `CHECKS` put theirs.
    """
    books, _ = january_books(world)
    association_id = books.association_id
    asked: list[UUID] = []

    def made_up(period: Any) -> Iterator[CloseCondition]:
        asked.append(period.id)
        yield CloseCondition("not_tied", False, "a made-up reason")

    january = _period(association_id).id
    with monkeypatch.context() as patch:
        patch.setattr(close_period, "close_conditions", made_up)
        assert _refusal(world, association_id, "2025-01") == (
            "not_tied",
            "a made-up reason",
        )
        assert asked == [january]
        response = world.client().get(f"/api/associations/{association_id}/close-desk")
        assert response.status_code == 200, response.content
        month = response.json()["month"]
        assert month["conditions"] == [
            {
                "code": "not_tied",
                "holds": False,
                "detail": "a made-up reason",
                "bank_account": None,
            }
        ]
        assert month["readiness"] == "not_tied"
        assert asked == [january, january]

    # With the real function the month closes.
    set_company(world.company.id)
    close(world.admin, association_id, "2025-01")
    assert asked == [january, january]
