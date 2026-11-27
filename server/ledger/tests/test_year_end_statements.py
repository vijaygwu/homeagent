"""The statements across a year end (L9-13 and L9-14 of
docs/specs/m1-9-year-end.md): closing a year changes no statement of that
year and no total of a later one, and a correction to a closed year changes
the fund balance and not the new year's result.

A line of a `year_end` entry counts as before the fiscal year it is dated
in. Every expected figure here is written out by hand, from the books of
`one_year` in year_end.py.
"""

from typing import Any
from uuid import UUID

import pytest

from actions.tests.world import World
from ledger.checks import year_end_problems
from ledger.models import JournalEntry
from ledger.tests.books import books_of
from ledger.tests.documents import bill, invoice
from ledger.tests.reporting import (
    STATEMENTS,
    assert_statements_tie,
    five,
    fund_of,
    general_entry,
    income_rows,
    position_rows,
    statement,
)
from ledger.tests.year_end import (
    ONE_YEAR_NET,
    ONE_YEAR_OPENING,
    OneYear,
    close_year,
    months,
    ready_to_close,
)

MONTHS_OF_2025 = months("2025-01", 12)
MONTHS_OF_2026 = months("2026-01", 12)


def _four(association_id: UUID, period: str) -> dict[str, dict[str, Any]]:
    """The four statements of one month."""
    return {name: statement(name, association_id, period) for name in STATEMENTS}


def _with_january(world: World) -> OneYear:
    """The books of `ready_to_close`, with January 2026 already in them:
    the unit is billed 30,000 on January 1, 6,000 of it for the reserve
    fund, and a landscaping invoice of 1,000 is dated January 15."""
    year = ready_to_close(world)
    bill(world.admin, year.unit_id, "2026-01", "2026-01-01", 30_000, 6_000)
    invoice(
        world.admin,
        year.books,
        year.landscaper_id,
        "expense_landscaping",
        "2026-01-15",
        1_000,
    )
    return year


def _trial_balance(world: World, association_id: UUID, period: str) -> dict[str, Any]:
    response = world.client("accountant").get(
        f"/api/associations/{association_id}/trial-balance", {"period": period}
    )
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    return body


def _trial_rows(body: dict[str, Any]) -> dict[str, tuple[int, ...]]:
    """Every account of a trial balance by code: its opening balance,
    signed with a debit positive, the month's debits and credits, and its
    closing balance, signed the same way."""
    return {
        account["code"]: (
            account["opening_debit_cents"] - account["opening_credit_cents"],
            account["debit_cents"],
            account["credit_cents"],
            account["closing_debit_cents"] - account["closing_credit_cents"],
        )
        for fund in body["funds"]
        for account in fund["accounts"]
    }


@pytest.mark.django_db
def test_statements_before_and_after_close(world: World) -> None:
    """protects=closing a year changes no statement of that year and no
    total of a later one;
    fails_when=a figure of the closed year moves, or the earlier result is
    counted twice or dropped;
    no_claim=hand-built books of two years.
    """
    year = _with_january(world)
    association_id = year.association_id
    before_2025 = {period: _four(association_id, period) for period in MONTHS_OF_2025}
    before_january = _four(association_id, "2026-01")
    before_march = _four(association_id, "2026-03")

    # Before the close, January 2026 shows 2025's result apart from the
    # fund balance accounts, as the result of earlier years.
    sheet = before_january["balance sheet"]
    assert position_rows(sheet)["3000"] == ONE_YEAR_OPENING["operating"] == 100_000
    assert position_rows(sheet)["3500"] == ONE_YEAR_OPENING["reserve"] == 200_000
    # January's own result: 24,000 of assessments less 1,000 of
    # landscaping, and 6,000 of reserve assessments.
    january_net = {"operating": 23_000, "reserve": 6_000}
    for fund in ("operating", "reserve"):
        fund_balance = fund_of(sheet, fund)["fund_balance"]
        assert fund_balance["prior_years_net_cents"] == ONE_YEAR_NET[fund]
        assert fund_balance["net_income_ytd_cents"] == january_net[fund]
        assert fund_balance["end_cents"] == (
            ONE_YEAR_OPENING[fund] + ONE_YEAR_NET[fund] + january_net[fund]
        )

    result = close_year(world.admin, association_id, "2025-01")
    entry = JournalEntry.objects.get(pk=result["closing_entry_id"])
    assert entry.entry_date.isoformat() == "2026-01-01"

    # The four statements of every month of 2025 are equal, figure for
    # figure: the entry is dated after each of those months' last days.
    for period in MONTHS_OF_2025:
        assert _four(association_id, period) == before_2025[period], period
    # December still shows the whole year's result as the year so far.
    december = before_2025["2025-12"]["balance sheet"]
    assert fund_of(december, "operating")["fund_balance"] == {
        "accounts": [
            {"code": "3000", "name": "Operating fund balance", "amount_cents": 100_000}
        ],
        "prior_years_net_cents": 0,
        "net_income_ytd_cents": 41_900,
        "end_cents": 141_900,
    }
    assert fund_of(december, "reserve")["fund_balance"]["net_income_ytd_cents"] == 9_800

    # January 2026 after the close.
    after = _four(association_id, "2026-01")
    sheet = after["balance sheet"]
    accounts = position_rows(sheet)
    # Each fund balance account shows its amount before plus the year's
    # result, and nothing is left as a result of earlier years.
    assert accounts["3000"] == 100_000 + 41_900
    assert accounts["3500"] == 200_000 + 9_800
    for fund in ("operating", "reserve"):
        was = fund_of(before_january["balance sheet"], fund)
        now = fund_of(sheet, fund)
        assert now["fund_balance"]["prior_years_net_cents"] == 0
        assert now["fund_balance"]["net_income_ytd_cents"] == january_net[fund]
        # `end_cents` and every total are what they were before the close.
        assert now["fund_balance"]["end_cents"] == was["fund_balance"]["end_cents"]
        for total in (
            "total_assets_cents",
            "total_liabilities_cents",
            "total_liabilities_and_fund_balance_cents",
        ):
            assert now[total] == was[total], (fund, total)
        assert now["assets"] == was["assets"]
        assert now["liabilities"] == was["liabilities"]
        # Each fund's assets equal its liabilities and fund balance.
        assert (
            now["total_assets_cents"] == now["total_liabilities_and_fund_balance_cents"]
        )
    assert fund_of(sheet, "operating")["fund_balance"]["end_cents"] == 164_900
    assert fund_of(sheet, "reserve")["fund_balance"]["end_cents"] == 215_800
    # Only the split moved: the other three statements of January are as
    # they were.
    for name in (
        "income statement",
        "owners' balances by age",
        "vendors' bills by age",
    ):
        assert after[name] == before_january[name], name

    # The income statement of January 2026 shows only January's own revenue
    # and expenses, in the month and in the year to date: the closing
    # entry, which is dated in the month, is in no figure.
    income = income_rows(after["income statement"])
    assert {code: figures for code, figures in income.items() if any(figures)} == {
        "4000": (24_000, 0, 24_000, 0, 0),
        "4500": (6_000, 0, 6_000, 0, 0),
        "6100": (1_000, 0, 1_000, 0, 0),
    }
    statement_of_january = after["income statement"]
    assert five(fund_of(statement_of_january, "operating")["net"])[:3] == (
        23_000,
        0,
        23_000,
    )
    assert five(fund_of(statement_of_january, "reserve")["net"])[2] == 6_000
    # March, with nothing dated after January: the year so far is still
    # January's own, and the fund balance accounts hold 2025.
    march = _four(association_id, "2026-03")
    for name in (
        "income statement",
        "owners' balances by age",
        "vendors' bills by age",
    ):
        assert march[name] == before_march[name], name
    for fund in ("operating", "reserve"):
        was = fund_of(before_march["balance sheet"], fund)["fund_balance"]
        now = fund_of(march["balance sheet"], fund)["fund_balance"]
        assert (now["prior_years_net_cents"], now["net_income_ytd_cents"]) == (
            0,
            january_net[fund],
        )
        assert now["end_cents"] == was["end_cents"]
        assert was["prior_years_net_cents"] == ONE_YEAR_NET[fund]

    # The trial balance of January 2026 shows the closing entry's debits
    # and credits, as it shows every entry, and its closing balances of
    # revenue and expense accounts are January's own.
    rows = _trial_rows(_trial_balance(world, association_id, "2026-01"))
    assert {
        code: figures
        for code, figures in rows.items()
        if code[0] in "34567" and any(figures)
    } == {
        # (opening, debits, credits, closing), a debit positive.
        "3000": (-100_000, 0, 41_900, -141_900),
        "3500": (-200_000, 0, 9_800, -209_800),
        # 48,000 closed by a debit, and 24,000 billed on January 1.
        "4000": (-48_000, 48_000, 24_000, -24_000),
        "4500": (-12_000, 12_000, 6_000, -6_000),
        "4600": (-300, 300, 0, 0),
        # 4,000 closed by a credit, and 1,000 invoiced on January 15.
        "6100": (4_000, 1_000, 4_000, 1_000),
        "6110": (900, 0, 900, 0),
        "6200": (1_200, 0, 1_200, 0),
        "7100": (2_500, 0, 2_500, 0),
    }
    # December's trial balance is as it was: nothing of the entry is in it.
    december_rows = _trial_rows(_trial_balance(world, association_id, "2025-12"))
    assert december_rows["4000"] == (-48_000, 0, 0, -48_000)
    assert december_rows["3000"] == (-100_000, 0, 0, -100_000)
    assert december_rows["6200"] == (0, 1_200, 0, 1_200)

    assert_statements_tie(association_id, every_month=True)
    assert year_end_problems(association_id) == []


@pytest.mark.django_db
def test_an_open_earlier_year_stays_apart_from_the_fund_balance(world: World) -> None:
    """While a year is not closed, a later month shows its result as the
    result of earlier years and not in the fund balance accounts, as before
    this child; once it is closed the split moves and the total does not.
    A `year_end` line dated after the month is not counted at all."""
    year = _with_january(world)
    association_id = year.association_id
    for period in ("2026-01", "2026-06", "2026-12"):
        sheet = statement("balance sheet", association_id, period)
        assert position_rows(sheet)["3000"] == 100_000, period
        assert (
            fund_of(sheet, "operating")["fund_balance"]["prior_years_net_cents"]
            == 41_900
        ), period
    ends = {
        period: fund_of(statement("balance sheet", association_id, period), "reserve")[
            "fund_balance"
        ]["end_cents"]
        for period in (*MONTHS_OF_2025, *MONTHS_OF_2026)
    }
    close_year(world.admin, association_id, "2025-01")
    for period, end_cents in ends.items():
        fund_balance = fund_of(
            statement("balance sheet", association_id, period), "reserve"
        )["fund_balance"]
        assert fund_balance["end_cents"] == end_cents, period
        closed = period >= "2026-01"
        assert fund_balance["prior_years_net_cents"] == 0, period
        assert fund_balance["accounts"][0]["amount_cents"] == (
            209_800 if closed else 200_000
        ), period


@pytest.mark.django_db
def test_prior_period_adjustment(world: World) -> None:
    """protects=a correction to a closed year changes the fund balance and
    not this year's result;
    fails_when=it shows on the income statement, or a fund goes out of
    balance;
    no_claim=one entry.
    """
    year = _with_january(world)
    association_id = year.association_id
    close_year(world.admin, association_id, "2025-01")
    income_before = {
        period: statement("income statement", association_id, period)
        for period in MONTHS_OF_2026
    }
    sheets_before = {
        period: statement("balance sheet", association_id, period)
        for period in MONTHS_OF_2026
    }
    assert position_rows(sheets_before["2026-03"])["3000"] == 141_900

    # A general entry dated in March 2026 that debits the operating fund
    # balance account and credits operating cash: 2,000 that 2025 should
    # not have counted as earned.
    general_entry(
        world.admin,
        books_of(association_id),
        "2026-03-10",
        "operating_fund_balance",
        "operating_cash",
        2_000,
    )

    # The income statement of every month of 2026 is as it was.
    for period in MONTHS_OF_2026:
        assert (
            statement("income statement", association_id, period)
            == (income_before[period])
        ), period
    for period in MONTHS_OF_2026:
        sheet = statement("balance sheet", association_id, period)
        was = sheets_before[period]
        lowered = 2_000 if period >= "2026-03" else 0
        # The fund balance account is lower by the entry's amount from
        # March on, and the year's result is not.
        assert position_rows(sheet)["3000"] == 141_900 - lowered, period
        assert position_rows(sheet)["1000"] == (position_rows(was)["1000"] - lowered), (
            period
        )
        operating = fund_of(sheet, "operating")
        assert (
            operating["fund_balance"]["net_income_ytd_cents"]
            == (fund_of(was, "operating")["fund_balance"]["net_income_ytd_cents"])
        ), period
        assert operating["fund_balance"]["prior_years_net_cents"] == 0, period
        assert operating["fund_balance"]["end_cents"] == (
            fund_of(was, "operating")["fund_balance"]["end_cents"] - lowered
        ), period
        # The reserve fund is as it was, and each fund is in balance.
        assert fund_of(sheet, "reserve") == fund_of(was, "reserve"), period
        for fund in sheet["funds"]:
            assert (
                fund["total_assets_cents"]
                == fund["total_liabilities_and_fund_balance_cents"]
            ), (period, fund["code"])
    # The statements of 2025 know nothing of it.
    december = statement("balance sheet", association_id, "2025-12")
    assert position_rows(december)["3000"] == 100_000
    assert_statements_tie(association_id, every_month=True)
    assert year_end_problems(association_id) == []
