"""Where a plan starts: the reserve fund on the last day of a closed month
and what the homes were last billed (criteria 13 to 16 and 25 of
docs/specs/f1-reserve-fund-planner.md). The amounts are written out here by
hand from the books each test posts.

The two figures of the demo's associations are held where the demo is
loaded, in server/world/tests/test_reserve_plan_demo.py.
"""

import datetime
from typing import Any

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from accounts.auth import StaffRequest
from actions.tests.world import World
from conftest import ApiClient
from ledger.statements import balance_sheet
from ledger.tests.books import new_association, new_books
from ledger.tests.budgeting import adopt, equal_months
from ledger.tests.closing import close
from ledger.tests.documents import bill
from reserves import api
from reserves.start import bills_a_year, latest_bill
from reserves.tests.support import (
    bill_all,
    close_through,
    closed_books,
    february,
    homes,
    nowhere,
    read_start,
    start_url,
    work_out,
)
from tenancy.context import set_company

pytestmark = pytest.mark.django_db

JANUARY_31 = datetime.date(2025, 1, 31)

# January of `closed_books` with two homes, by hand.
JANUARY = {
    "period": "2025-01",
    "as_of": "2025-01-31",
    "months_left": 11,
    "cash_cents": 200_000,
    "owed_by_operating_cents": 12_000,
    "owed_to_vendors_cents": 4_000,
    "balance_cents": 208_000,
    "year_first_month": "2025-01",
    "year_billed_cents": 12_000,
    "year_interest_cents": 0,
    "year_spent_cents": 4_000,
    "homes": 2,
    "latest_bill": "2025-01",
    "bills_a_year": 12,
    "bills": [{"homes": 2, "assessment_cents": 30_000, "reserve_cents": 6_000}],
}
# February after it: 12,000 more billed, and 5,000 moved from what the
# operating fund owes to the fund's own cash.
FEBRUARY = {
    **JANUARY,
    "period": "2025-02",
    "as_of": "2025-02-28",
    "months_left": 10,
    "cash_cents": 205_000,
    "owed_by_operating_cents": 19_000,
    "balance_cents": 220_000,
    "year_billed_cents": 24_000,
    "latest_bill": "2025-02",
}


def test_the_start_is_the_balance_sheets(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=a plan starts from the ledger's own figure and its three
    parts (criterion 13);
    fails_when=the balance is another than the balance sheet's, an unpaid
    bill or a transfer still owed is left out, the year so far is wrong, or
    the month asked for is not the one answered;
    no_claim=that the ledger's figure is right is the ledger's own tests'.
    """
    books, unit_ids = closed_books(world)
    client = clients["read_only"]
    assert read_start(client, books.association_id)["start"] == JANUARY
    set_company(world.company.id)
    february(world, books, unit_ids)
    latest = read_start(client, books.association_id)
    assert latest["closed"] == ["2025-02", "2025-01"]
    assert latest["start"] == FEBRUARY
    # The earlier month reads as it did.
    asked = read_start(client, books.association_id, "2025-01")
    assert asked["start"] == JANUARY and asked["closed"] == latest["closed"]
    set_company(world.company.id)
    for start in (JANUARY, FEBRUARY):
        sheet = balance_sheet(
            books.association_id, datetime.date.fromisoformat(f"{start['period']}-01")
        )
        assert sheet is not None
        (reserve,) = [fund for fund in sheet["funds"] if fund["code"] == "reserve"]
        assert reserve["fund_balance"]["end_cents"] == start["balance_cents"]


def test_the_years_and_the_budget_beside_the_start(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=the form is offered whole years by the association's own
    fiscal year, and the budget of the plan's first one;
    fails_when=a first row is the wrong rest of a year, a year is named by
    another than the calendar year it starts in, the years are not thirty,
    or the budget is another year's;
    no_claim=the form's own words.
    """
    books, _ = closed_books(world)
    client = clients["accountant"]
    body = read_start(client, books.association_id)
    assert body["budget"] is None
    assert len(body["years"]) == 30
    assert body["years"][0] == {
        "year": 2025,
        "first_month": "2025-02",
        "last_month": "2025-12",
        "months": 11,
    }
    assert body["years"][-1] == {
        "year": 2054,
        "first_month": "2054-01",
        "last_month": "2054-12",
        "months": 12,
    }
    set_company(world.company.id)
    adopt(
        world.admin,
        books,
        "2025-01",
        reserve_assessment_revenue=equal_months(7_000),
        operating_assessment_revenue=equal_months(50_000),
    )
    adopt(world.admin, books, "2026-01", reserve_assessment_revenue=equal_months(8_000))
    assert read_start(client, books.association_id)["budget"] == {
        "first_month": "2025-01",
        "contribution_cents": 84_000,
    }
    # With no month of the year left the first row is the next one, and so
    # is the budget.
    set_company(world.company.id)
    close_through(world.admin, books.association_id, "2025-12")
    body = read_start(client, books.association_id)
    assert body["start"]["months_left"] == 0
    assert body["years"][0]["first_month"] == "2026-01"
    assert body["budget"] == {"first_month": "2026-01", "contribution_cents": 96_000}

    # The fixture's second association, whose fiscal year starts in
    # February, is closed through January.
    other = read_start(client, world.company.association_ids[1])
    assert other["start"]["year_first_month"] == "2024-02"
    assert other["start"]["months_left"] == 0
    assert other["years"][0] == {
        "year": 2025,
        "first_month": "2025-02",
        "last_month": "2026-01",
        "months": 12,
    }


def test_what_the_start_reading_refuses(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=a plan is offered from a closed month alone (criterion 14);
    fails_when=an open month, a month the books do not hold or an
    association with no books gives a start, or one with no closed month
    gives anything but a null;
    no_claim=the page's words for each.
    """
    client = clients["admin"]
    books, _ = closed_books(world)
    url = start_url(books.association_id)
    for month, code in (("2025-02", "period_open"), ("2024-12", "no_period")):
        response = client.get(url, {"period": month})
        assert (response.status_code, response.json()) == (422, {"detail": code})
    for month in ("2025-13", "2025-1", "January"):
        response = client.get(url, {"period": month})
        assert response.status_code == 422
        assert isinstance(response.json()["detail"], list)
    set_company(world.company.id)
    unset = new_association(world.admin)
    response = client.get(start_url(unset))
    assert (response.status_code, response.json()) == (422, {"detail": "not_set_up"})
    set_company(world.company.id)
    none_closed = new_books(world.admin, reserve=1_000)
    assert read_start(client, none_closed.association_id) == {
        "closed": [],
        "start": None,
        "budget": None,
        "years": [],
    }
    response = client.get(start_url(nowhere()))
    assert (response.status_code, response.json()) == (404, {"detail": "not_found"})


# --- What the homes were last billed -----------------------------------------------------


@pytest.mark.parametrize(
    ("labels", "latest", "a_year"),
    [
        ((("2025-01", "2025-01-01"),), "2025-01", 12),
        # The later due day, whatever the label.
        ((("2025-01", "2025-01-01"), ("2025-Q1", "2025-01-02")), "2025-Q1", 4),
        ((("2025", "2025-01-15"), ("2025-01", "2025-01-01")), "2025", 1),
        # Of two that share the day, the one for fewer months.
        ((("2025-Q1", "2025-01-01"), ("2025-01", "2025-01-01")), "2025-01", 12),
        ((("2025", "2025-01-01"), ("2025-Q1", "2025-01-01")), "2025-Q1", 4),
        ((("2025", "2025-01-01"), ("2025-01", "2025-01-01")), "2025-01", 12),
        # Of two alike, the later.
        ((("2025-02", "2025-01-01"), ("2025-01", "2025-01-01")), "2025-02", 12),
        ((("2025-Q1", "2025-01-01"), ("2025-Q2", "2025-01-01")), "2025-Q2", 4),
        # One that is due after the day is not looked at.
        ((("2025-01", "2025-01-01"), ("2025-02", "2025-02-01")), "2025-01", 12),
    ],
)
def test_which_bill_is_the_latest(
    world: World, labels: tuple[tuple[str, str], ...], latest: str, a_year: int
) -> None:
    """protects=a home's part follows from the bill it had last
    (criteria 15 and 16);
    fails_when=another label is taken, by its day, by the months it covers
    or by its order, or the bills a year are not its form's;
    no_claim=the two labels are billed to the same homes here.
    """
    books = new_books(world.admin)
    unit_ids = homes(books.association_id, 2)
    for number, (label, due) in enumerate(labels, start=1):
        bill_all(world.admin, unit_ids, label, due, 10_000 * number, 1_000)
    found = latest_bill(books.association_id, JANUARY_31)
    assert found.label == latest and bills_a_year(latest) == a_year
    amount = 10_000 * (1 + [label for label, _ in labels].index(latest))
    assert found.bills == [
        {"homes": 2, "assessment_cents": amount, "reserve_cents": 1_000}
    ]


def _worked(client: ApiClient, world: World, association_id: Any) -> dict[str, Any]:
    """A plan of 10,000.00 asked for once, in 2026."""
    plan: dict[str, Any] = work_out(
        client,
        association_id,
        special_assessment={
            "year": 2026,
            "amount_cents": 1_000_000,
            "document_id": None,
            "section_number": None,
        },
        contribution_yearly_cents=10_000_000,
    )["plan"]
    set_company(world.company.id)
    return plan


def test_homes_billed_unlike_each_pay_their_part(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=a home pays by what the ledger billed it, and the plan
    counts what the parts add up to (criterion 15);
    fails_when=12 homes at 300.00 and 8 at 450.00 do not give 416.67 and
    625.00 for 10,000.00, or 10,000.04 is not what is counted;
    no_claim=every way to divide is held in test_projection.py.
    """
    books = new_books(world.admin, reserve=100_000)
    unit_ids = homes(books.association_id, 20)
    bill_all(world.admin, unit_ids[:12], "2025-01", "2025-01-01", 30_000, 3_000)
    bill_all(world.admin, unit_ids[12:], "2025-01", "2025-01-10", 45_000, 3_000)
    close(world.admin, books.association_id, "2025-01")
    plan = _worked(clients["manager"], world, books.association_id)
    assert plan["start"]["bills"] == [
        {"homes": 12, "assessment_cents": 30_000, "reserve_cents": 3_000},
        {"homes": 8, "assessment_cents": 45_000, "reserve_cents": 3_000},
    ]
    special = plan["special_assessment"]
    assert [part["part_cents"] for part in special["parts"]] == [41_667, 62_500]
    assert (special["asked_cents"], special["counted_cents"]) == (1_000_000, 1_000_004)


@pytest.mark.parametrize(
    "case", ["not_billed", "due_later", "added_later", "no_bill", "no_home"]
)
def test_no_part_where_not_every_home_was_billed(
    world: World, clients: dict[str, ApiClient], case: str
) -> None:
    """protects=no home is told a part that leaves another home out
    (criterion 15);
    fails_when=a part is given, or another amount than the one asked is
    counted, where one home was not billed, was billed for a day after the
    closed month, was added after it, or where there is no bill or no home;
    no_claim=the page's sentence for each.
    """
    books = new_books(world.admin, reserve=100_000)
    unit_ids = homes(books.association_id, 0 if case == "no_home" else 3)
    billed = {"not_billed": 2, "due_later": 2, "added_later": 3}.get(case, 0)
    bill_all(world.admin, unit_ids[:billed], "2025-01", "2025-01-01", 30_000, 3_000)
    if case == "due_later":
        bill(world.admin, unit_ids[2], "2025-01", "2025-02-01", 30_000, 3_000)
    close(world.admin, books.association_id, "2025-01")
    if case == "added_later":
        homes(books.association_id, 1)
    plan = _worked(clients["manager"], world, books.association_id)
    start = plan["start"]
    assert start["homes"] == {"added_later": 4, "no_home": 0}.get(case, 3)
    assert (start["latest_bill"], start["bills_a_year"], start["bills"]) == (
        (None, None, None) if billed == 0 else ("2025-01", 12, None)
    )
    special = plan["special_assessment"]
    assert special["parts"] is None
    assert (special["asked_cents"], special["counted_cents"]) == (1_000_000, 1_000_000)


@pytest.mark.parametrize(("label", "a_year"), [("2025-Q1", 4), ("2025", 1)])
def test_a_quarters_and_a_years_bill_give_parts_of_one(
    world: World, clients: dict[str, ApiClient], label: str, a_year: int
) -> None:
    """protects=a raise is said by the bill a home knows (criterion 16);
    fails_when=a home billed by the quarter or the year is given a month's
    part;
    no_claim=the words "a quarter" and "a year" are the page's.
    """
    books = new_books(world.admin, reserve=100_000)
    unit_ids = homes(books.association_id, 4)
    bill_all(world.admin, unit_ids, label, "2025-01-01", 90_000, 9_000)
    close(world.admin, books.association_id, "2025-01")
    plan = work_out(
        clients["manager"],
        books.association_id,
        raise_dues={"from_year": 2026, "yearly_cents": 160_000},
    )["plan"]
    assert plan["start"]["bills_a_year"] == a_year
    (part,) = plan["raise_dues"]["parts"]
    # 1,600.00 a year over four homes is 400.00 each.
    assert part["part_cents"] == 40_000 // a_year


# --- What it costs to ask ----------------------------------------------------------------


@pytest.mark.parametrize("count", [20, 400])
def test_the_start_takes_at_most_seven_statements(world: World, count: int) -> None:
    """protects=the form opens as fast for a large association as for a
    small one (criterion 25);
    fails_when=the reading sends more than seven statements for 20 homes or
    for 400;
    no_claim=the statements that find who is asking are the session's and
    are not counted, and no time is measured.
    """
    books, _ = closed_books(world, count)
    for period in (None, "2025-01"):
        with CaptureQueriesContext(connection) as captured:
            answered = api.reserve_plan_start(
                StaffRequest(), books.association_id, period
            )
        assert answered.status_code == 200
        assert answered.value["start"]["homes"] == count
        assert len(captured) <= 7, [query["sql"] for query in captured]
