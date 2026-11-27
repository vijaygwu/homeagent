"""Test support for the four statements: the statements as a test reads
them, the ties every set of books must hold as of every month end, and
books of three months whose figures the tests write out by hand.

Not a test module.
"""

import datetime
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

from actions.actor import Actor
from actions.tests.world import World
from conftest import executed
from ledger import statements
from ledger.balances import account_balances
from ledger.models import Account, JournalEntry, Period
from ledger.tests.books import Books, books_of, new_books, set_up_payload
from ledger.tests.documents import bill, invoice, new_vendor, pay

INCOME_FIGURES = (
    "month_actual_cents",
    "month_budget_cents",
    "ytd_actual_cents",
    "ytd_budget_cents",
    "annual_budget_cents",
)
AGE_COLUMNS = (
    "days_0_30_cents",
    "days_31_60_cents",
    "days_61_90_cents",
    "days_over_90_cents",
)
# The four statements by the name the tests give them.
STATEMENTS = {
    "balance sheet": statements.balance_sheet,
    "income statement": statements.income_statement,
    "owners' balances by age": statements.receivables_aging,
    "vendors' bills by age": statements.payables_aging,
}
PAYABLE_ROLES = {"operating": "operating_payable", "reserve": "reserve_payable"}


def first_day(period: str) -> datetime.date:
    """The first day of a month written YYYY-MM."""
    return datetime.date(int(period[:4]), int(period[5:]), 1)


def statement(name: str, association_id: UUID, period: str) -> dict[str, Any]:
    """One of the four statements of an association for a month, which
    must have a period."""
    body = STATEMENTS[name](association_id, first_day(period))
    assert body is not None, (name, period)
    return body


def fund_of(body: dict[str, Any], code: str) -> dict[str, Any]:
    """The fund with that code in a statement that lists funds."""
    (fund,) = [fund for fund in body["funds"] if fund["code"] == code]
    assert isinstance(fund, dict)
    return fund


def five(row: dict[str, Any]) -> tuple[int, ...]:
    """The five figures of a row of the income statement."""
    return tuple(row[name] for name in INCOME_FIGURES)


def income_rows(body: dict[str, Any]) -> dict[str, tuple[int, ...]]:
    """Every account of an income statement by code, with its five
    figures."""
    return {
        account["code"]: five(account)
        for fund in body["funds"]
        for account in (*fund["revenue_accounts"], *fund["expense_accounts"])
    }


def position_rows(body: dict[str, Any]) -> dict[str, int]:
    """Every account of a balance sheet by code, with its amount."""
    return {
        account["code"]: account["amount_cents"]
        for fund in body["funds"]
        for account in (
            *fund["assets"],
            *fund["liabilities"],
            *fund["fund_balance"]["accounts"],
        )
    }


def ages(row: dict[str, Any]) -> tuple[int, ...]:
    """The four age columns of a row of an aging statement."""
    return tuple(row[name] for name in AGE_COLUMNS)


def receivable_rows(body: dict[str, Any]) -> dict[UUID, tuple[int, ...]]:
    """Every unit of owners' balances by age: its four ages and what it has
    paid ahead."""
    return {
        item["unit"]["id"]: (*ages(item), item["prepaid_cents"])
        for item in body["items"]
    }


def payable_rows(body: dict[str, Any], fund: str) -> dict[UUID, tuple[int, ...]]:
    """Every vendor of one fund of vendors' bills by age, with its four
    ages."""
    return {item["vendor"]["id"]: ages(item) for item in fund_of(body, fund)["items"]}


def month_ends(association_id: UUID, every_month: bool = False) -> list[str]:
    """Every month of the association's ledger from the month of its first
    entry to the month of its last, written YYYY-MM; its first month alone
    when it has no entry. With `every_month`, every month of the ledger."""
    periods = [
        period.isoformat()[:7]
        for period in Period.objects.filter(association_id=association_id)
        .order_by("first_day")
        .values_list("first_day", flat=True)
    ]
    if every_month:
        return periods
    dates = sorted(
        JournalEntry.objects.filter(association_id=association_id).values_list(
            "entry_date", flat=True
        )
    )
    if not dates:
        return periods[:1]
    first, last = dates[0].isoformat()[:7], dates[-1].isoformat()[:7]
    return [period for period in periods if first <= period <= last]


def assert_statements_tie(association_id: UUID, every_month: bool = False) -> None:
    """L8-10, and the three ties of L8-13, as of every month end from the
    association's first entry to its last, or of every month of its ledger
    with `every_month`: every fund's balance sheet is in balance, both
    aging statements agree with the books, and each fund's net income for
    the year so far is the income statement's. Every total of the four
    statements is the sum of its rows, and every balance the statements
    show is the one the journal gives, read here through
    `ledger/balances.py` and not through the statements' own SQL."""
    accounts = {
        account.code: account
        for account in Account.objects.filter(association_id=association_id)
    }
    role_ids = {account.role: account.id for account in accounts.values()}
    for period in month_ends(association_id, every_month):
        last_day = Period.objects.get(
            association_id=association_id, first_day=first_day(period)
        ).last_day
        balances = account_balances(association_id, last_day)
        position = statement("balance sheet", association_id, period)
        income = statement("income statement", association_id, period)
        receivables = statement("owners' balances by age", association_id, period)
        payables = statement("vendors' bills by age", association_id, period)

        # The income statement: each fund's three rows of totals are the
        # sums and the difference, for all five figures.
        for fund in income["funds"]:
            for name in INCOME_FIGURES:
                revenue = sum(account[name] for account in fund["revenue_accounts"])
                expenses = sum(account[name] for account in fund["expense_accounts"])
                assert fund["revenue"][name] == revenue, (period, fund["code"], name)
                assert fund["expenses"][name] == expenses, (period, fund["code"], name)
                assert fund["net"][name] == revenue - expenses, (period, name)

        # The balance sheet: in balance, fund by fund.
        listed = set()
        for fund in position["funds"]:
            where = (period, fund["code"])
            fund_balance = fund["fund_balance"]
            for account in fund["assets"]:
                assert account["amount_cents"] == balances[accounts[account["code"]].id]
            for account in (*fund["liabilities"], *fund_balance["accounts"]):
                assert (
                    account["amount_cents"] == -balances[accounts[account["code"]].id]
                )
            listed |= {
                account["code"]
                for account in (
                    *fund["assets"],
                    *fund["liabilities"],
                    *fund_balance["accounts"],
                )
            }
            assert fund["total_assets_cents"] == sum(
                account["amount_cents"] for account in fund["assets"]
            ), where
            assert fund["total_liabilities_cents"] == sum(
                account["amount_cents"] for account in fund["liabilities"]
            ), where
            assert fund_balance["end_cents"] == (
                sum(account["amount_cents"] for account in fund_balance["accounts"])
                + fund_balance["prior_years_net_cents"]
                + fund_balance["net_income_ytd_cents"]
            ), where
            assert fund["total_liabilities_and_fund_balance_cents"] == (
                fund["total_liabilities_cents"] + fund_balance["end_cents"]
            ), where
            assert (
                fund["total_assets_cents"]
                == fund["total_liabilities_and_fund_balance_cents"]
            ), where
            # The year so far is the income statement's, for the same month.
            assert (
                fund_balance["net_income_ytd_cents"]
                == fund_of(income, fund["code"])["net"]["ytd_actual_cents"]
            ), where
        # Every asset, liability and equity account of the chart is listed.
        assert listed == {
            code
            for code, account in accounts.items()
            if account.type in ("asset", "liability", "equity")
        }, period

        # Owners' balances by age agree with the two control accounts.
        totals = receivables["totals"]
        for name in (*AGE_COLUMNS, "owed_cents", "prepaid_cents"):
            assert totals[name] == sum(item[name] for item in receivables["items"])
        for item in receivables["items"]:
            assert item["owed_cents"] == sum(ages(item)), period
            assert item["owed_cents"] or item["prepaid_cents"], period
        assert receivables["units_owing"] == sum(
            1 for item in receivables["items"] if item["owed_cents"] > 0
        )
        assert receivables["units_in_credit"] == sum(
            1 for item in receivables["items"] if item["prepaid_cents"] > 0
        )
        assert (
            receivables["receivable_account_cents"]
            == balances[role_ids["assessments_receivable"]]
        ), period
        assert (
            receivables["prepaid_account_cents"]
            == -balances[role_ids["prepaid_assessments"]]
        ), period
        assert totals["owed_cents"] == receivables["receivable_account_cents"], period
        assert totals["prepaid_cents"] == receivables["prepaid_account_cents"], period

        # Vendors' bills by age agree with each fund's payable account.
        assert [fund["code"] for fund in payables["funds"]] == ["operating", "reserve"]
        for fund in payables["funds"]:
            where = (period, fund["code"])
            for name in (*AGE_COLUMNS, "owed_cents"):
                assert fund["totals"][name] == sum(
                    item[name] for item in fund["items"]
                ), where
            for item in fund["items"]:
                assert item["owed_cents"] == sum(ages(item)) != 0, where
            assert (
                fund["payable_account_cents"]
                == -balances[role_ids[PAYABLE_ROLES[fund["code"]]]]
            ), where
            assert fund["totals"]["owed_cents"] == fund["payable_account_cents"], where


def july_books(actor: Actor, first_period: str = "2025-01", **opening: int) -> Books:
    """A new association whose fiscal year starts in July, with a ledger
    whose first month is `first_period`."""
    association_id = UUID(
        executed(
            "create_association",
            {
                "name": f"July Association {uuid4().hex[:8]}",
                "kind": "hoa",
                "state": "TX",
                "fiscal_year_start_month": 7,
            },
            actor,
        )["association_id"]
    )
    executed(
        "set_up_ledger", set_up_payload(association_id, first_period, **opening), actor
    )
    return books_of(association_id)


def general_entry(
    actor: Actor, books: Books, entry_date: str, debit: str, credit: str, cents: int
) -> str:
    """Post a general entry of two lines, which must succeed, and return
    the entry's id."""
    entry_id: str = executed(
        "post_journal_entry",
        books.entry(
            (debit, "debit", cents), (credit, "credit", cents), entry_date=entry_date
        ),
        actor,
    )["entry_id"]
    return entry_id


@dataclass(frozen=True)
class ThreeMonths:
    """Books of January to March 2025 whose statements the tests write out
    by hand: see `three_months`."""

    books: Books
    unit_id: UUID
    # The fixture's vendor, which sent the two operating invoices, and a
    # second vendor, which sent the reserve invoice.
    landscaper_id: UUID
    roofer_id: UUID


def three_months(world: World) -> ThreeMonths:
    """A new association with 100,000 cents of operating cash and 200,000
    of reserve cash on January 1, and one unit.

    January. The unit is billed 30,000 on the 1st, 6,000 of it for the
    reserve fund, and pays it on the 10th. A landscaping invoice of 4,000
    is dated the 20th. A general entry of the 22nd spends 900 of operating
    cash on the pool.

    February. The unit is billed the same on the 1st. On the 5th the pool
    entry of January is reversed. A roofing invoice of 2,500, which the
    reserve fund bears, is dated the 10th. A general entry of the 12th
    spends 1,500 on the pool. A plumbing invoice of 1,200 is dated the
    15th. On the 20th the unit pays 10,000 of the 30,000 it owes.

    March. A general entry of the 3rd takes 300 of interest back out of
    the reserve cash, so that interest income has a debit and no credit. On
    the 5th the unit pays 25,000: 20,000 settles February and 5,000 is paid
    ahead.

    No bill is approved or paid, so every invoice stays owed.
    """
    admin = world.admin
    books = new_books(admin, operating=100_000, reserve=200_000)
    unit_id = world.fresh_unit(books.association_id)
    landscaper_id = world.company.vendor_id
    roofer_id = new_vendor(admin, "roofing")

    bill(admin, unit_id, "2025-01", "2025-01-01", 30_000, 6_000)
    pay(admin, unit_id, "2025-01-10", 30_000)
    invoice(admin, books, landscaper_id, "expense_landscaping", "2025-01-20", 4_000)
    pool = general_entry(
        admin, books, "2025-01-22", "expense_pool", "operating_cash", 900
    )

    bill(admin, unit_id, "2025-02", "2025-02-01", 30_000, 6_000)
    executed(
        "reverse_journal_entry",
        {"entry_id": pool, "entry_date": "2025-02-05", "memo": "Posted in error"},
        admin,
    )
    invoice(admin, books, roofer_id, "expense_roofing", "2025-02-10", 2_500)
    general_entry(admin, books, "2025-02-12", "expense_pool", "operating_cash", 1_500)
    invoice(admin, books, landscaper_id, "expense_plumbing", "2025-02-15", 1_200)
    pay(admin, unit_id, "2025-02-20", 10_000)

    general_entry(
        admin, books, "2025-03-03", "reserve_interest_income", "reserve_cash", 300
    )
    pay(admin, unit_id, "2025-03-05", 25_000)
    return ThreeMonths(books, unit_id, landscaper_id, roofer_id)
