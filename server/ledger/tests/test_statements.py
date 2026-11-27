"""The four statements on books built by commands (L8-9 to L8-12 and
L8-14): the income statement against the budget, the balance sheet, owners'
balances by age and vendors' bills by age, with every expected figure
written out by hand.

Every test here ends with `assert_statements_tie`: as of every month end
the funds are in balance, both aging statements agree with the books, and
the balance sheet's year so far is the income statement's.
"""

import datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import World
from conftest import executed
from ledger import statements
from ledger.tests.books import Books, new_association, new_books
from ledger.tests.budgeting import EXPENSE_MONTHS, REVENUE_MONTHS, adopt
from ledger.tests.documents import bill, invoice, new_vendor, pay
from ledger.tests.payments import approve, new_bill, pay_bill
from ledger.tests.reporting import (
    STATEMENTS,
    ThreeMonths,
    assert_statements_tie,
    first_day,
    five,
    fund_of,
    income_rows,
    july_books,
    payable_rows,
    position_rows,
    receivable_rows,
    statement,
    three_months,
)
from tenancy.models import Association, Unit, Vendor

# Twelve unequal months for two more accounts of a budget.
RESERVE_REVENUE_MONTHS = [20_000 + 100 * month for month in range(12)]
ROOFING_MONTHS = [5_000 + 10 * month for month in range(12)]
ZEROS = (0, 0, 0, 0, 0)


def _figures(*five_figures: int) -> dict[str, int]:
    """The five figures of a row of the income statement, in the order the
    spec lists them: month actual, month budget, year to date actual, year
    to date budget, annual budget."""
    month_actual, month_budget, ytd_actual, ytd_budget, annual_budget = five_figures
    return {
        "month_actual_cents": month_actual,
        "month_budget_cents": month_budget,
        "ytd_actual_cents": ytd_actual,
        "ytd_budget_cents": ytd_budget,
        "annual_budget_cents": annual_budget,
    }


def _row(code: str, name: str, *five_figures: int) -> dict[str, Any]:
    return {"code": code, "name": name, **_figures(*(five_figures or ZEROS))}


def _account(code: str, name: str, amount_cents: int) -> dict[str, Any]:
    return {"code": code, "name": name, "amount_cents": amount_cents}


def _head(books: Books, period: str, last_day: int) -> dict[str, Any]:
    """What every statement starts with, for an open month of 2025."""
    name = Association.objects.get(pk=books.association_id).name
    day = first_day(period)
    return {
        "association": {"id": books.association_id, "name": name},
        "period": {
            "label": period,
            "first_day": day,
            "last_day": day.replace(day=last_day),
            "status": "open",
            "closed_at": None,
        },
    }


def _adopt_for_three_months(world: World, months: ThreeMonths) -> None:
    """The 2025 budget of the three months' books: four accounts, twelve
    unequal months each, adopted on the year's first day."""
    adopt(
        world.admin,
        months.books,
        "2025-01",
        operating_assessment_revenue=REVENUE_MONTHS,
        expense_landscaping=EXPENSE_MONTHS,
        reserve_assessment_revenue=RESERVE_REVENUE_MONTHS,
        expense_roofing=ROOFING_MONTHS,
    )


# --- L8-9: the income statement -------------------------------------------------


@pytest.mark.django_db
def test_income_statement_figures(world: World) -> None:
    """protects=a month and a year so far are shown by fund against the
    budget;
    fails_when=a figure is on the wrong side, in the wrong month, the wrong
    year or the wrong fund;
    no_claim=books of a few entries; two fiscal year starts.
    """
    months = three_months(world)
    books = months.books
    _adopt_for_three_months(world, months)

    # February, whole: every revenue and expense account of the chart, by
    # fund and in code order, with zeros where it has no line. The budget's
    # February is the second of its twelve unequal months, and its year so
    # far the first two.
    assert statement("income statement", books.association_id, "2025-02") == {
        **_head(books, "2025-02", 28),
        "fiscal_year": {"first_month": "2025-01", "last_month": "2025-12"},
        "budget": {"first_month": "2025-01", "adopted_on": datetime.date(2025, 1, 1)},
        "funds": [
            {
                "code": "operating",
                "name": "Operating fund",
                "revenue_accounts": [
                    _row(
                        "4000",
                        "Assessments",
                        24_000,
                        101_000,
                        48_000,
                        201_000,
                        1_266_000,
                    ),
                ],
                "expense_accounts": [
                    _row("6100", "Landscaping", 0, 40_700, 4_000, 80_700, 526_200),
                    # January's 900 was reversed in February, where 1,500
                    # more was spent: 600 in the month, 1,500 in the year.
                    _row("6110", "Pool", 600, 0, 1_500, 0, 0),
                    _row("6120", "Janitorial"),
                    _row("6130", "Pest control"),
                    _row("6200", "Plumbing", 1_200, 0, 1_200, 0, 0),
                    _row("6210", "Electrical"),
                    _row("6220", "Heating and cooling"),
                    _row("6230", "General repairs"),
                    _row("6240", "Tree service"),
                    _row("6300", "Bank fees"),
                ],
                "revenue": _figures(24_000, 101_000, 48_000, 201_000, 1_266_000),
                "expenses": _figures(1_800, 40_700, 6_700, 80_700, 526_200),
                "net": _figures(22_200, 60_300, 41_300, 120_300, 739_800),
            },
            {
                "code": "reserve",
                "name": "Reserve fund",
                "revenue_accounts": [
                    _row(
                        "4500",
                        "Reserve assessments",
                        6_000,
                        20_100,
                        12_000,
                        40_100,
                        246_600,
                    ),
                    _row("4600", "Interest income"),
                ],
                "expense_accounts": [
                    _row("7100", "Roofing", 2_500, 5_010, 2_500, 10_010, 60_660),
                    _row("7200", "Painting"),
                    _row("7300", "Paving"),
                ],
                "revenue": _figures(6_000, 20_100, 12_000, 40_100, 246_600),
                "expenses": _figures(2_500, 5_010, 2_500, 10_010, 60_660),
                "net": _figures(3_500, 15_090, 9_500, 30_090, 185_940),
            },
        ],
    }

    # January: the pool entry is still an expense of 900, and the budget's
    # month and year so far are its first month.
    january = statement("income statement", books.association_id, "2025-01")
    rows = income_rows(january)
    assert rows["4000"] == (24_000, 100_000, 24_000, 100_000, 1_266_000)
    assert rows["6100"] == (4_000, 40_000, 4_000, 40_000, 526_200)
    assert rows["6110"] == (900, 0, 900, 0, 0)
    assert rows["4500"] == (6_000, 20_000, 6_000, 20_000, 246_600)
    assert rows["7100"] == (0, 5_000, 0, 5_000, 60_660)
    assert five(fund_of(january, "operating")["net"]) == (
        19_100,
        60_000,
        19_100,
        60_000,
        739_800,
    )

    # March: interest income has a debit of 300 and no credit, so the
    # month's figure is negative, and with no assessment billed the reserve
    # fund's revenue and its net income for the month are negative too.
    march = statement("income statement", books.association_id, "2025-03")
    rows = income_rows(march)
    assert rows["4600"] == (-300, 0, -300, 0, 0)
    assert rows["4500"] == (0, 20_200, 12_000, 60_300, 246_600)
    reserve = fund_of(march, "reserve")
    assert five(reserve["revenue"]) == (-300, 20_200, 11_700, 60_300, 246_600)
    assert five(reserve["expenses"]) == (0, 5_020, 2_500, 15_030, 60_660)
    assert five(reserve["net"]) == (-300, 15_180, 9_200, 45_270, 185_940)
    # The operating fund had no entry in March but the payment, which is
    # neither revenue nor an expense.
    assert five(fund_of(march, "operating")["net"]) == (
        0,
        102_000 - 41_400,
        41_300,
        303_000 - 122_100,
        739_800,
    )
    # December: the year so far is the whole budget.
    december = income_rows(
        statement("income statement", books.association_id, "2025-12")
    )
    assert december["4000"] == (0, 111_000, 48_000, 1_266_000, 1_266_000)
    assert december["6100"] == (0, 47_700, 4_000, 526_200, 526_200)
    assert_statements_tie(books.association_id)


@pytest.mark.django_db
def test_income_statement_without_a_budget(world: World) -> None:
    """With no budget for the fiscal year the body says so with `"budget":
    null` and every one of the three budget figures is zero; a budget for
    another year is not used; and an account the budget does not name has
    zeros beside accounts that have amounts."""
    months = three_months(world)
    association_id = months.books.association_id
    before = statement("income statement", association_id, "2025-02")
    assert before["budget"] is None
    assert before["fiscal_year"] == {"first_month": "2025-01", "last_month": "2025-12"}
    rows = income_rows(before)
    assert len(rows) == 16
    assert rows["4000"] == (24_000, 0, 48_000, 0, 0)
    assert rows["6110"] == (600, 0, 1_500, 0, 0)
    assert all(row[1] == row[3] == row[4] == 0 for row in rows.values())
    for fund in before["funds"]:
        for total in ("revenue", "expenses", "net"):
            assert five(fund[total])[1::2] == (0, 0), total
            assert fund[total]["annual_budget_cents"] == 0

    # A budget for the year after, and one for the year before, change
    # nothing of 2025.
    adopt(world.admin, months.books, "2026-01")
    adopt(world.admin, months.books, "2024-01")
    assert statement("income statement", association_id, "2025-02") == before

    # Once the year's own budget is adopted its amounts are shown, and an
    # account it does not name still shows zeros.
    adopt(
        world.admin, months.books, "2025-01", expense_pool=[70 * m for m in range(12)]
    )
    after = statement("income statement", association_id, "2025-02")
    assert after["budget"] == {
        "first_month": "2025-01",
        "adopted_on": datetime.date(2025, 1, 1),
    }
    rows = income_rows(after)
    assert rows["6110"] == (600, 70, 1_500, 70, 70 * 66)
    assert rows["4000"] == (24_000, 0, 48_000, 0, 0)
    assert_statements_tie(association_id)


@pytest.mark.django_db
def test_income_statement_of_a_fiscal_year_that_starts_in_july(world: World) -> None:
    """For an association whose year starts in July, the statement for
    August has the fiscal year from 2025-07, a year to date of July and
    August only, and the budget whose first month is 2025-07. The statement
    for June belongs to the year before, which began before the ledger
    did."""
    admin = world.admin
    books = july_books(admin, "2025-01")
    association_id = books.association_id
    unit_id = world.fresh_unit(association_id)
    vendor_id = world.company.vendor_id
    # June, before the fiscal year: 8,000 of operating revenue, 2,000 of
    # reserve revenue and 1,000 of landscaping.
    bill(admin, unit_id, "2025-06", "2025-06-01", 10_000, 2_000)
    invoice(admin, books, vendor_id, "expense_landscaping", "2025-06-10", 1_000)
    # July and August: the same assessment each month, 700 of plumbing in
    # July and 300 of landscaping in August.
    bill(admin, unit_id, "2025-07", "2025-07-01", 10_000, 2_000)
    invoice(admin, books, vendor_id, "expense_plumbing", "2025-07-15", 700)
    bill(admin, unit_id, "2025-08", "2025-08-01", 10_000, 2_000)
    invoice(admin, books, vendor_id, "expense_landscaping", "2025-08-20", 300)
    adopt(admin, books, "2025-07")

    august = statement("income statement", association_id, "2025-08")
    assert august["fiscal_year"] == {"first_month": "2025-07", "last_month": "2026-06"}
    assert august["budget"] == {
        "first_month": "2025-07",
        "adopted_on": datetime.date(2025, 7, 1),
    }
    rows = income_rows(august)
    # July and August, not June: 16,000 and not 24,000; 300 and not 1,300.
    # August is the budget's second month.
    assert rows["4000"] == (8_000, 101_000, 16_000, 201_000, 1_266_000)
    assert rows["6100"] == (300, 40_700, 300, 80_700, 526_200)
    assert rows["6200"] == (0, 0, 700, 0, 0)
    assert rows["4500"] == (2_000, 0, 4_000, 0, 0)
    assert five(fund_of(august, "operating")["net"]) == (
        7_700,
        60_300,
        15_000,
        120_300,
        739_800,
    )
    july = income_rows(statement("income statement", association_id, "2025-07"))
    assert july["4000"] == (8_000, 100_000, 8_000, 100_000, 1_266_000)
    assert july["6100"] == (0, 40_000, 0, 40_000, 526_200)

    # June is the twelfth month of the year from 2024-07, which has no
    # budget. Its year so far is everything the ledger holds by then.
    june = statement("income statement", association_id, "2025-06")
    assert june["fiscal_year"] == {"first_month": "2024-07", "last_month": "2025-06"}
    assert june["budget"] is None
    rows = income_rows(june)
    assert rows["4000"] == (8_000, 0, 8_000, 0, 0)
    assert rows["6100"] == (1_000, 0, 1_000, 0, 0)
    # With that year's budget adopted, June is its twelfth month and the
    # year so far is all twelve.
    adopt(admin, books, "2024-07")
    rows = income_rows(statement("income statement", association_id, "2025-06"))
    assert rows["4000"] == (8_000, 111_000, 8_000, 1_266_000, 1_266_000)
    assert rows["6100"] == (1_000, 47_700, 1_000, 526_200, 526_200)
    # And August still reads the budget of its own year.
    assert statement("income statement", association_id, "2025-08") == august
    assert_statements_tie(association_id)


# --- L8-10: the balance sheet ---------------------------------------------------


@pytest.mark.django_db
def test_balance_sheet_balances(world: World) -> None:
    """protects=each fund's assets equal its liabilities and fund balance,
    with earlier years apart from this year;
    fails_when=a fund is out of balance, or a month before the year is
    counted in the year;
    no_claim=hand-built books.
    """
    months = three_months(world)
    books = months.books
    association_id = books.association_id

    # The end of February, whole.
    assert statement("balance sheet", association_id, "2025-02") == {
        **_head(books, "2025-02", 28),
        "fiscal_year": {"first_month": "2025-01", "last_month": "2025-12"},
        "funds": [
            {
                "code": "operating",
                "name": "Operating fund",
                "assets": [
                    _account("1000", "Operating cash", 138_500),
                    _account("1200", "Assessments receivable", 20_000),
                ],
                "total_assets_cents": 158_500,
                "liabilities": [
                    _account("2000", "Accounts payable", 5_200),
                    _account("2100", "Prepaid assessments", 0),
                    _account("2900", "Due to (from) reserve fund", 12_000),
                ],
                "total_liabilities_cents": 17_200,
                "fund_balance": {
                    "accounts": [_account("3000", "Operating fund balance", 100_000)],
                    "prior_years_net_cents": 0,
                    "net_income_ytd_cents": 41_300,
                    "end_cents": 141_300,
                },
                "total_liabilities_and_fund_balance_cents": 158_500,
            },
            {
                "code": "reserve",
                "name": "Reserve fund",
                "assets": [
                    _account("1500", "Reserve cash", 200_000),
                    _account("1900", "Due from (to) operating fund", 12_000),
                ],
                "total_assets_cents": 212_000,
                "liabilities": [_account("2500", "Accounts payable, reserve", 2_500)],
                "total_liabilities_cents": 2_500,
                "fund_balance": {
                    "accounts": [_account("3500", "Replacement fund balance", 200_000)],
                    "prior_years_net_cents": 0,
                    "net_income_ytd_cents": 9_500,
                    "end_cents": 209_500,
                },
                "total_liabilities_and_fund_balance_cents": 212_000,
            },
        ],
    }

    # The end of January and the end of March, fund by fund: total assets,
    # total liabilities, the year so far, the fund balance at the end.
    def totals(period: str, fund: str) -> tuple[int, ...]:
        body = fund_of(statement("balance sheet", association_id, period), fund)
        return (
            body["total_assets_cents"],
            body["total_liabilities_cents"],
            body["fund_balance"]["net_income_ytd_cents"],
            body["fund_balance"]["end_cents"],
            body["total_liabilities_and_fund_balance_cents"],
        )

    assert totals("2025-01", "operating") == (129_100, 10_000, 19_100, 119_100, 129_100)
    assert totals("2025-01", "reserve") == (206_000, 0, 6_000, 206_000, 206_000)
    assert totals("2025-03", "operating") == (163_500, 22_200, 41_300, 141_300, 163_500)
    assert totals("2025-03", "reserve") == (211_700, 2_500, 9_200, 209_200, 211_700)
    # March: the 5,000 paid ahead is a liability, and the receivable is nil.
    march = position_rows(statement("balance sheet", association_id, "2025-03"))
    assert (march["1200"], march["2100"], march["1500"]) == (0, 5_000, 199_700)

    # A fund that has only spent shows a loss, and a fund balance below
    # zero, with their signs: the reserve fund of books with no opening
    # cash, after one roofing invoice.
    poor = new_books(world.admin)
    invoice(world.admin, poor, months.roofer_id, "expense_roofing", "2025-01-15", 2_500)
    reserve = fund_of(
        statement("balance sheet", poor.association_id, "2025-01"), "reserve"
    )
    assert reserve["total_assets_cents"] == 0
    assert reserve["total_liabilities_cents"] == 2_500
    assert reserve["fund_balance"] == {
        "accounts": [_account("3500", "Replacement fund balance", 0)],
        "prior_years_net_cents": 0,
        "net_income_ytd_cents": -2_500,
        "end_cents": -2_500,
    }
    assert reserve["total_liabilities_and_fund_balance_cents"] == 0
    assert_statements_tie(poor.association_id)
    assert_statements_tie(association_id)


@pytest.mark.django_db
def test_balance_sheet_keeps_earlier_years_apart(world: World) -> None:
    """In an association whose year starts in July and whose books start in
    June, the balance sheet for July shows June's revenue less expenses as
    the results of earlier years and not in the year so far; and the total
    does not move with where the year is cut."""
    admin = world.admin
    books = july_books(admin, "2025-06", operating=50_000)
    association_id = books.association_id
    unit_id = world.fresh_unit(association_id)
    vendor_id = world.company.vendor_id
    # June: 8,000 of operating revenue less 1,000 of landscaping, and 2,000
    # of reserve revenue. July: 8,000 less 700 of plumbing, and 2,000.
    bill(admin, unit_id, "2025-06", "2025-06-01", 10_000, 2_000)
    invoice(admin, books, vendor_id, "expense_landscaping", "2025-06-10", 1_000)
    bill(admin, unit_id, "2025-07", "2025-07-01", 10_000, 2_000)
    invoice(admin, books, vendor_id, "expense_plumbing", "2025-07-15", 700)

    july = statement("balance sheet", association_id, "2025-07")
    assert july["fiscal_year"] == {"first_month": "2025-07", "last_month": "2026-06"}
    operating = fund_of(july, "operating")
    assert operating["fund_balance"] == {
        "accounts": [_account("3000", "Operating fund balance", 50_000)],
        "prior_years_net_cents": 7_000,
        "net_income_ytd_cents": 7_300,
        "end_cents": 64_300,
    }
    assert operating["total_assets_cents"] == 70_000
    assert operating["total_liabilities_cents"] == 5_700
    assert operating["total_liabilities_and_fund_balance_cents"] == 70_000
    assert fund_of(july, "reserve")["fund_balance"] == {
        "accounts": [_account("3500", "Replacement fund balance", 0)],
        "prior_years_net_cents": 2_000,
        "net_income_ytd_cents": 2_000,
        "end_cents": 4_000,
    }
    # The year so far is the income statement's for the same month.
    income = statement("income statement", association_id, "2025-07")
    assert fund_of(income, "operating")["net"]["ytd_actual_cents"] == 7_300
    assert fund_of(income, "reserve")["net"]["ytd_actual_cents"] == 2_000

    # June is the last month of the year from 2024-07, which began before
    # the ledger did: nothing is earlier than that year, and June is in it.
    june = statement("balance sheet", association_id, "2025-06")
    assert june["fiscal_year"] == {"first_month": "2024-07", "last_month": "2025-06"}
    assert fund_of(june, "operating")["fund_balance"] == {
        "accounts": [_account("3000", "Operating fund balance", 50_000)],
        "prior_years_net_cents": 0,
        "net_income_ytd_cents": 7_000,
        "end_cents": 57_000,
    }
    # August has no entry: the two parts stay as they were in July.
    august = fund_of(statement("balance sheet", association_id, "2025-08"), "operating")
    assert august["fund_balance"] == operating["fund_balance"]
    assert_statements_tie(association_id)


# --- L8-11: owners' balances by age ---------------------------------------------


@pytest.mark.django_db
def test_receivables_age(world: World) -> None:
    """protects=what each unit owes is shown by how long it has been due,
    and money paid ahead as credit;
    fails_when=an amount is in the wrong column at a boundary, a later
    payment counts, or the total leaves the control account;
    no_claim=one association.
    """
    admin = world.admin
    books = new_books(admin)
    association_id = books.association_id
    four, part, ahead, both = (world.fresh_unit(association_id) for _ in range(4))

    # Four charges due on the first of January to April, and no payment.
    for number, cents in enumerate((1_000, 2_000, 3_000, 4_000), start=1):
        bill(admin, four, f"2025-{number:02d}", f"2025-{number:02d}-01", cents)
    # Two charges of 10,000; 4,000 is paid on February 10, and the rest on
    # March 3.
    bill(admin, part, "2025-01", "2025-01-01", 10_000)
    bill(admin, part, "2025-02", "2025-02-01", 10_000)
    pay(admin, part, "2025-02-10", 4_000)
    pay(admin, part, "2025-03-03", 16_000)
    # 5,000 paid on January 20, before the charge it is for falls due on
    # February 1.
    pay(admin, ahead, "2025-01-20", 5_000)
    bill(admin, ahead, "2025-02", "2025-02-01", 5_000)
    # The same, and then a charge due January 10 that is billed afterwards:
    # the money is already promised to February, so in January the unit
    # owes and is in credit at once.
    pay(admin, both, "2025-01-20", 5_000)
    bill(admin, both, "2025-02", "2025-02-01", 5_000)
    bill(admin, both, "2025-01", "2025-01-10", 3_000)

    def rows(period: str) -> dict[UUID, tuple[int, ...]]:
        return receivable_rows(
            statement("owners' balances by age", association_id, period)
        )

    # April 30: the charges of the first unit are 29, 60, 88 and 119 days
    # old, one in each of the four columns.
    assert rows("2025-04")[four] == (4_000, 3_000, 2_000, 1_000, 0)

    # January 31, whole. A charge due on the 1st is 30 days old.
    january = statement("owners' balances by age", association_id, "2025-01")
    labels = dict(
        Unit.objects.filter(association_id=association_id).values_list("id", "label")
    )

    def item(unit_id: UUID, *figures: int) -> dict[str, Any]:
        first, second, third, fourth, prepaid = figures
        return {
            "unit": {"id": unit_id, "label": labels[unit_id]},
            "days_0_30_cents": first,
            "days_31_60_cents": second,
            "days_61_90_cents": third,
            "days_over_90_cents": fourth,
            "owed_cents": first + second + third + fourth,
            "prepaid_cents": prepaid,
        }

    expected = [
        item(four, 1_000, 0, 0, 0, 0),
        item(part, 10_000, 0, 0, 0, 0),
        # Paid ahead: credit, and nothing owed.
        item(ahead, 0, 0, 0, 0, 5_000),
        # Owes January's 3,000 and holds 5,000 for February.
        item(both, 3_000, 0, 0, 0, 5_000),
    ]
    assert january == {
        **_head(books, "2025-01", 31),
        "items": sorted(expected, key=lambda row: row["unit"]["label"]),
        "totals": {
            "days_0_30_cents": 14_000,
            "days_31_60_cents": 0,
            "days_61_90_cents": 0,
            "days_over_90_cents": 0,
            "owed_cents": 14_000,
            "prepaid_cents": 10_000,
        },
        # The fourth unit counts in both.
        "units_owing": 3,
        "units_in_credit": 2,
        "receivable_account_cents": 14_000,
        "prepaid_account_cents": 10_000,
    }

    # February 28. The part payment of the 10th went to the oldest charge,
    # which keeps 6,000 open at 58 days; February's whole 10,000 is 27 days
    # old. The payment of March 3 lowers nothing yet. The money paid ahead
    # met its charge on the 1st: that unit neither owes nor is in credit,
    # and is not listed. The fourth unit's February is settled and its
    # January charge, 49 days old, is still open.
    assert rows("2025-02") == {
        four: (2_000, 1_000, 0, 0, 0),
        part: (10_000, 6_000, 0, 0, 0),
        both: (0, 3_000, 0, 0, 0),
    }
    # March 31: the payment of the 3rd has settled the second unit.
    assert rows("2025-03") == {
        four: (3_000, 2_000, 1_000, 0, 0),
        both: (0, 0, 3_000, 0, 0),
    }
    march = statement("owners' balances by age", association_id, "2025-03")
    assert (march["units_owing"], march["units_in_credit"]) == (2, 0)
    assert march["totals"]["owed_cents"] == march["receivable_account_cents"] == 9_000
    assert_statements_tie(association_id)


# An age in days, and the column it falls in: 0 to 30, 31 to 60, 61 to 90,
# over 90.
AGE_BOUNDARIES = {0: 0, 30: 0, 31: 1, 60: 1, 61: 2, 90: 2, 91: 3}
# The month the boundaries are read for, and its last day.
BOUNDARY_PERIOD = "2025-07"
BOUNDARY_DAY = datetime.date(2025, 7, 31)


def _aged(days: int, cents: int) -> tuple[int, ...]:
    """`cents` in the column an age of `days` falls in."""
    return tuple(cents if column == AGE_BOUNDARIES[days] else 0 for column in range(4))


@pytest.mark.parametrize("days", list(AGE_BOUNDARIES))
@pytest.mark.django_db
def test_receivables_age_boundaries(world: World, days: int) -> None:
    """A charge that fell due 30, 31, 60, 61, 90 and 91 days before the
    month's last day is in the first, second, second, third, third and
    fourth column; one due on the last day itself is in the first."""
    books = new_books(world.admin)
    unit_id = world.fresh_unit(books.association_id)
    due = BOUNDARY_DAY - datetime.timedelta(days=days)
    bill(world.admin, unit_id, "2025-07", due.isoformat(), 1_000)
    body = statement("owners' balances by age", books.association_id, BOUNDARY_PERIOD)
    assert receivable_rows(body) == {unit_id: (*_aged(days, 1_000), 0)}
    assert body["totals"]["owed_cents"] == 1_000
    # The day after the month's last day is not in the month at all.
    late = world.fresh_unit(books.association_id)
    bill(world.admin, late, "2025-08", "2025-08-01", 700)
    again = statement("owners' balances by age", books.association_id, BOUNDARY_PERIOD)
    assert receivable_rows(again) == receivable_rows(body)
    assert_statements_tie(books.association_id)


@pytest.mark.django_db
def test_receivables_rows_are_in_label_order(world: World) -> None:
    """Units are listed in the order of their labels by code point, so a
    capital letter comes before a small one and `10` before `9`, whatever
    order they were made or billed in."""
    books = new_books(world.admin)
    units = {}
    for label in ("b2", "10", "B2", "9", "a1", "A1"):
        units[label] = UUID(
            executed(
                "create_unit",
                {
                    "association_id": str(books.association_id),
                    "label": label,
                    "street": f"{label} Order Way",
                    "city": "Springfield",
                    "postal_code": "00000",
                },
                world.admin,
            )["unit_id"]
        )
    for label in ("9", "a1", "B2", "10", "A1", "b2"):
        bill(world.admin, units[label], "2025-01", "2025-01-01", 500)
    body = statement("owners' balances by age", books.association_id, "2025-01")
    assert [item["unit"]["label"] for item in body["items"]] == [
        "10",
        "9",
        "A1",
        "B2",
        "a1",
        "b2",
    ]
    assert [item["unit"]["id"] for item in body["items"]] == [
        units[label] for label in ("10", "9", "A1", "B2", "a1", "b2")
    ]
    assert_statements_tie(books.association_id)


# --- L8-12: vendors' bills by age -----------------------------------------------


@pytest.mark.django_db
def test_payables_age(world: World) -> None:
    """protects=what each vendor is owed is shown by fund and by age;
    fails_when=a bill is in the wrong fund or column, or a later payment
    counts;
    no_claim=two vendors.
    """
    admin, accountant = world.admin, world.actors["accountant"]
    books = new_books(admin, operating=100_000, reserve=50_000)
    association_id = books.association_id
    landscaper = world.company.vendor_id
    roofer = new_vendor(admin, "roofing")

    # An operating bill of January 20, approved on the 25th and paid on
    # February 3: owed at the end of January, gone at the end of February.
    paid_later = new_bill(admin, books, landscaper, 4_000, "2025-01-20")
    approve(admin, paid_later, "2025-01-25")
    pay_bill(accountant, paid_later, "2025-02-03", 4_000)
    # A reserve bill of January 10 that nobody pays.
    new_bill(admin, books, roofer, 2_500, "2025-01-10", "expense_roofing")
    # The same vendor sends an operating bill on February 20, which is
    # approved and not paid: it is listed under each fund it has a bill of.
    approved = new_bill(admin, books, roofer, 700, "2025-02-20", "expense_plumbing")
    approve(admin, approved, "2025-02-21")
    # A bill of February 25 that is paid on the 27th is never owed at a
    # month's end.
    in_the_month = new_bill(admin, books, landscaper, 300, "2025-02-25")
    approve(admin, in_the_month, "2025-02-26")
    pay_bill(accountant, in_the_month, "2025-02-27", 300)

    names = dict(Vendor.objects.values_list("id", "name"))

    def item(vendor_id: UUID, *figures: int) -> dict[str, Any]:
        first, second, third, fourth = figures
        return {
            "vendor": {"id": vendor_id, "name": names[vendor_id]},
            "days_0_30_cents": first,
            "days_31_60_cents": second,
            "days_61_90_cents": third,
            "days_over_90_cents": fourth,
            "owed_cents": first + second + third + fourth,
        }

    def fund(code: str, name: str, *items: dict[str, Any]) -> dict[str, Any]:
        totals = {
            column: sum(row[column] for row in items)
            for column in (
                "days_0_30_cents",
                "days_31_60_cents",
                "days_61_90_cents",
                "days_over_90_cents",
                "owed_cents",
            )
        }
        return {
            "code": code,
            "name": name,
            "items": list(items),
            "totals": totals,
            "payable_account_cents": totals["owed_cents"],
        }

    # January 31, whole: each bill under the fund of its expense account,
    # 11 and 21 days old.
    assert statement("vendors' bills by age", association_id, "2025-01") == {
        **_head(books, "2025-01", 31),
        "funds": [
            fund("operating", "Operating fund", item(landscaper, 4_000, 0, 0, 0)),
            fund("reserve", "Reserve fund", item(roofer, 2_500, 0, 0, 0)),
        ],
    }
    # February 28, whole: the bill paid on the 3rd is gone, the reserve
    # bill is 49 days old, and the approved bill is owed until it is paid.
    assert statement("vendors' bills by age", association_id, "2025-02") == {
        **_head(books, "2025-02", 28),
        "funds": [
            fund("operating", "Operating fund", item(roofer, 700, 0, 0, 0)),
            fund("reserve", "Reserve fund", item(roofer, 0, 2_500, 0, 0)),
        ],
    }
    # May 31: 100 and 141 days old.
    may = statement("vendors' bills by age", association_id, "2025-05")
    assert payable_rows(may, "operating") == {roofer: (0, 0, 0, 700)}
    assert payable_rows(may, "reserve") == {roofer: (0, 0, 0, 2_500)}
    assert_statements_tie(association_id)


@pytest.mark.parametrize("days", list(AGE_BOUNDARIES))
@pytest.mark.django_db
def test_payables_age_boundaries(world: World, days: int) -> None:
    """A bill invoiced 30, 31, 60, 61, 90 and 91 days before the month's
    last day is in the first, second, second, third, third and fourth
    column, counted from its invoice date; one invoiced on the last day
    itself is in the first, and one invoiced the day after is not in the
    month."""
    books = new_books(world.admin)
    vendor_id = world.company.vendor_id
    invoiced = BOUNDARY_DAY - datetime.timedelta(days=days)
    new_bill(world.admin, books, vendor_id, 1_000, invoiced.isoformat())
    new_bill(world.admin, books, vendor_id, 700, "2025-08-01")
    body = statement("vendors' bills by age", books.association_id, BOUNDARY_PERIOD)
    assert payable_rows(body, "operating") == {vendor_id: _aged(days, 1_000)}
    assert payable_rows(body, "reserve") == {}
    assert fund_of(body, "operating")["payable_account_cents"] == 1_000
    assert_statements_tie(books.association_id)


@pytest.mark.django_db
def test_payables_rows_are_in_name_order_and_a_fund_may_be_empty(world: World) -> None:
    """Vendors are listed in the order of their names by code point, and a
    fund that owes nothing is still there, with no row, zero totals and its
    payable account."""
    books = new_books(world.admin)
    suffix = uuid4().hex[:6]
    vendors = {}
    for name in ("beta", "Zeta", "alpha", "Beta"):
        vendors[name] = UUID(
            executed(
                "create_vendor",
                {"name": f"{name} {suffix}", "trade": "plumbing"},
                world.admin,
            )["vendor_id"]
        )
    for name in ("alpha", "Beta", "Zeta", "beta"):
        new_bill(
            world.admin, books, vendors[name], 400, "2025-01-15", "expense_plumbing"
        )
    body = statement("vendors' bills by age", books.association_id, "2025-01")
    operating, reserve = body["funds"]
    assert [item["vendor"]["id"] for item in operating["items"]] == [
        vendors[name] for name in ("Beta", "Zeta", "alpha", "beta")
    ]
    assert reserve == {
        "code": "reserve",
        "name": "Reserve fund",
        "items": [],
        "totals": {
            "days_0_30_cents": 0,
            "days_31_60_cents": 0,
            "days_61_90_cents": 0,
            "days_over_90_cents": 0,
            "owed_cents": 0,
        },
        "payable_account_cents": 0,
    }
    assert_statements_tie(books.association_id)


# --- L8-14, and a month with no books ---------------------------------------------


@pytest.mark.parametrize("name", list(STATEMENTS))
@pytest.mark.django_db
def test_statement_is_one_query(world: World, name: str) -> None:
    """protects=a statement is one moment of the database;
    fails_when=a function runs two statements;
    no_claim=query count only; no concurrent writer.
    """
    months = three_months(world)
    _adopt_for_three_months(world, months)
    association_id = months.books.association_id
    function = STATEMENTS[name]
    assert function.__module__ == "ledger.statements"
    for period in ("2025-01", "2025-02", "2025-12"):
        with CaptureQueriesContext(connection) as captured:
            body = function(association_id, first_day(period))
        assert body is not None
        assert len(captured) == 1, [query["sql"][:80] for query in captured]
        assert captured[0]["sql"].lstrip().startswith("WITH head AS")
    # A month with no period is one statement too, and so is an association
    # that does not exist.
    for missing in ((association_id, "2026-01"), (uuid4(), "2025-01")):
        with CaptureQueriesContext(connection) as captured:
            assert function(missing[0], first_day(missing[1])) is None
        assert len(captured) == 1
    assert_statements_tie(association_id)


@pytest.mark.django_db
def test_labels_and_names_are_ordered_by_code_point_in_the_sql(
    world: World, books: Books
) -> None:
    """Where the rows of a statement are ordered by a label or a name, the
    statement that runs says `COLLATE "C"`. The two tests of the order of
    rows cannot tell whether it does on this project's database image,
    whose own order of text is already by code point; on a database with
    another collation they would. This test reads the words of the SQL
    that ran."""
    ordered: dict[str, list[str]] = {}
    for name, function in STATEMENTS.items():
        with CaptureQueriesContext(connection) as captured:
            assert function(books.association_id, first_day("2025-01")) is not None
        (query,) = captured
        # Every line of the statement that orders rows, with no other place
        # in it that does.
        ordered[name] = [
            " ".join(line.split())
            for line in query["sql"].splitlines()
            if line.lstrip().startswith("ORDER BY")
        ]
        assert query["sql"].count("ORDER BY") == len(ordered[name]), name
    assert ordered == {
        "balance sheet": ["ORDER BY f.code, a.code"],
        "income statement": ["ORDER BY f.code, a.code"],
        "owners' balances by age": ['ORDER BY u.label COLLATE "C", u.id'],
        "vendors' bills by age": ['ORDER BY f.code, v.name COLLATE "C", v.id'],
    }
    assert_statements_tie(books.association_id)


@pytest.mark.django_db
def test_statements_need_a_period(world: World, books: Books) -> None:
    """Each of the four functions returns nothing for an association that
    does not exist, for one with no ledger, and for a month the ledger has
    no period for; and a body for the first and for the last of its
    months."""
    no_ledger = new_association(world.admin)
    assert set(STATEMENTS) == {
        "balance sheet",
        "income statement",
        "owners' balances by age",
        "vendors' bills by age",
    }
    assert {function.__name__ for function in STATEMENTS.values()} == {
        "balance_sheet",
        "income_statement",
        "receivables_aging",
        "payables_aging",
    }
    for function in STATEMENTS.values():
        assert function(uuid4(), first_day("2025-01")) is None
        assert function(no_ledger, first_day("2025-01")) is None
        for period in ("2024-12", "2026-01"):
            assert function(books.association_id, first_day(period)) is None
        # A day that is not the first of a month names no period.
        assert function(books.association_id, datetime.date(2025, 1, 2)) is None
        for period in ("2025-01", "2025-12"):
            body = function(books.association_id, first_day(period))
            assert body is not None
            assert body["period"]["label"] == period
            assert body["association"]["id"] == books.association_id
    assert statements.FISCAL_YEAR_MONTHS == 12
    assert_statements_tie(books.association_id)
