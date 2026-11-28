"""The month's sheet and the plan of a manager's report.

What a report to a board must say follows from the month's figures by
rules, so code decides it and no model does. `report_sheet` reads a closed
month and returns its sheet: the figures a report can rest on, each with a
name, a text and a value; for each expense account its two largest bills
of the year so far; and the largest bill that waits. `report_plan` reads a
sheet, and nothing else, and returns the items of the report in order:
cash, the result, up to three accounts well over their budget, the owners,
and the bills that wait.

The sheet is built from the content a board packet of that month would
hold (`packets.content.build_content`) and one reading of the bills, so a
figure of a report and the same figure of the packet cannot disagree.
Nothing here changes a row.

An amount's value is written in dollars with two decimals and commas
between thousands, a negative one with `-` before it: `1,234.56`, `0.40`,
`-80.00`. A count's value is its digits. A model is handed these texts and
code checks that it wrote them back, so the same function writes every
amount, and `cents_of` reads one back.
"""

import datetime
import hashlib
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from django.db.models import Exists, OuterRef

from ledger.models import Period, VendorBill, VendorPayment
from packets.content import build_content
from world.generator import dump_line

# The kinds of item a plan can hold, in the plan's order.
CASH = "cash"
RESULT = "result"
OVER_BUDGET = "over_budget"
OWNERS = "owners"
BILLS_WAITING = "bills_waiting"
KINDS = (CASH, RESULT, OVER_BUDGET, OWNERS, BILLS_WAITING)

# The fund whose result a report states.
OPERATING = "operating"
# The two figures that are counts. Every other figure is an amount.
COUNT_FIGURES = ("owners.units_owing", "vendors.vendors_owed")

# An account is well over its budget of the year so far when it is over by
# at least this many cents and by at least half of that budget. A firm
# cannot set these: they are the spec's.
WELL_OVER_CENTS = 100_000
# At most this many accounts are reported, the ones over by the most.
MAX_OVER_BUDGET = 3
# How many of an account's bills the sheet keeps: its largest.
LARGEST_BILLS = 2

_AMOUNT = re.compile(r"-?\d{1,3}(?:,\d{3})*\.\d{2}")
_COUNT = re.compile(r"\d+")


def amount(cents: int) -> str:
    """An amount as the sheet writes it: dollars with commas between
    thousands, a point and two decimals, and `-` before a negative one."""
    dollars, rest = divmod(abs(cents), 100)
    return f"{'-' if cents < 0 else ''}{dollars:,}.{rest:02d}"


def cents_of(value: str) -> int:
    """The cents of an amount the sheet wrote. Raises ValueError for a text
    that is not one."""
    if _AMOUNT.fullmatch(value) is None:
        raise ValueError(f"{value!r} is not an amount of the sheet")
    digits = value.lstrip("-").replace(",", "").replace(".", "")
    return -int(digits) if value.startswith("-") else int(digits)


def count_of(value: str) -> int:
    """The whole number of a count the sheet wrote. Raises ValueError for a
    text that is not one."""
    if _COUNT.fullmatch(value) is None:
        raise ValueError(f"{value!r} is not a count of the sheet")
    return int(value)


@dataclass(frozen=True)
class Figure:
    """One figure of the sheet."""

    name: str
    text: str
    value: str

    @property
    def is_count(self) -> bool:
        return self.name in COUNT_FIGURES

    def as_json(self) -> dict[str, str]:
        return {"name": self.name, "text": self.text, "value": self.value}


@dataclass(frozen=True)
class Bill:
    """One vendor bill of the sheet. The vendor's name, the invoice number
    and the description are as they are stored: they come from outside the
    company and are data, never instructions."""

    account_code: str
    account_name: str
    vendor: str
    invoice_number: str
    # Written YYYY-MM-DD.
    invoice_date: str
    description: str
    amount: str

    def as_json(self) -> dict[str, Any]:
        return {
            "account": {"code": self.account_code, "name": self.account_name},
            "vendor": self.vendor,
            "invoice_number": self.invoice_number,
            "invoice_date": self.invoice_date,
            "description": self.description,
            "amount": self.amount,
        }


@dataclass(frozen=True)
class Account:
    """An expense account the sheet has figures of."""

    code: str
    name: str


@dataclass(frozen=True)
class Sheet:
    """What a report of one closed month can rest on."""

    # In the order of the spec's table; where a row stands for several, by
    # fund in the summary's order and then by account code.
    figures: tuple[Figure, ...]
    # The expense accounts whose spending or budget of the year so far is
    # not zero, in the figures' order.
    accounts: tuple[Account, ...]
    # For each expense account that has any, its largest bills of the year
    # so far, the larger first; the accounts by fund and then by code.
    largest_bills: tuple[Bill, ...]
    # The largest bill that waits at the month's end, or None.
    largest_waiting: Bill | None

    def figure(self, name: str) -> Figure | None:
        return next((figure for figure in self.figures if figure.name == name), None)

    def as_json(self) -> dict[str, Any]:
        """The sheet, figures and bills, as plain JSON data. The accounts
        are not repeated: each one's code is in its figures' names and its
        name in their texts."""
        return {
            "figures": [figure.as_json() for figure in self.figures],
            "largest_bills": [bill.as_json() for bill in self.largest_bills],
            "largest_waiting": (
                None if self.largest_waiting is None else self.largest_waiting.as_json()
            ),
        }

    @property
    def figures_sha256(self) -> str:
        """The SHA-256 of the sheet as one line of the world's canonical
        JSON: it changes when a figure or a bill of the sheet does, and not
        otherwise."""
        return hashlib.sha256(dump_line(self.as_json()).encode("ascii")).hexdigest()


# --- The sheet -----------------------------------------------------------------------


def _fund_figures(summary: dict[str, Any], budgeted: bool) -> list[Figure]:
    """The cash of each fund, and the operating fund's result of the month
    and of the year so far against its budget."""
    funds = summary["funds"]
    figures = [
        Figure(
            f"cash.{fund['code']}",
            f"Cash of the {fund['name']} at the month's end",
            amount(fund["cash_cents"]),
        )
        for fund in funds
    ]
    operating = next((fund for fund in funds if fund["code"] == OPERATING), None)
    if operating is None:
        raise ValueError("the association has no operating fund")
    result = operating["net_income_ytd_cents"]
    figures += [
        Figure(
            f"result_month.{OPERATING}",
            "Result of the month, operating fund",
            amount(operating["net_income_month_cents"]),
        ),
        Figure(
            f"result_ytd.{OPERATING}",
            "Result of the year so far, operating fund",
            amount(result),
        ),
    ]
    budget = operating["budget_net_ytd_cents"] if budgeted else None
    if budget is not None:
        figures.append(
            Figure(
                f"budget_result_ytd.{OPERATING}",
                "Budgeted result of the year so far, operating fund",
                amount(budget),
            )
        )
        if result > budget:
            figures.append(
                Figure(
                    f"ahead_ytd.{OPERATING}",
                    "The year so far is ahead of its budget by",
                    amount(result - budget),
                )
            )
        elif result < budget:
            figures.append(
                Figure(
                    f"behind_ytd.{OPERATING}",
                    "The year so far is behind its budget by",
                    amount(budget - result),
                )
            )
    return figures


def _owner_and_vendor_figures(summary: dict[str, Any]) -> list[Figure]:
    owners, vendors = summary["owners"], summary["vendors"]
    return [
        Figure("owners.units_owing", "Homes that owe", str(owners["units_owing"])),
        Figure("owners.owed", "Owed by owners", amount(owners["owed_cents"])),
        Figure(
            "owners.over_90",
            "Owed by owners for more than 90 days",
            amount(owners["over_90_cents"]),
        ),
        Figure("vendors.vendors_owed", "Vendors owed", str(vendors["vendors_owed"])),
        Figure("vendors.owed", "Owed to vendors", amount(vendors["owed_cents"])),
        Figure(
            "vendors.over_90",
            "Owed to vendors for more than 90 days",
            amount(vendors["over_90_cents"]),
        ),
    ]


def _account_figures(
    summary: dict[str, Any], income: dict[str, Any], budgeted: bool
) -> tuple[list[Figure], list[Account]]:
    """What each expense account spent in the year so far, its budget of
    the year so far, and how far over it is: the accounts whose spending or
    budget of the year so far is not zero, by fund in the summary's order
    and then by account code. Without a budget only the spending."""
    by_fund = {fund["code"]: fund for fund in income["funds"]}
    rows: list[dict[str, Any]] = []
    for fund in summary["funds"]:
        of_fund = by_fund.get(fund["code"], {}).get("expense_accounts", [])
        rows += sorted(
            (
                account
                for account in of_fund
                if account["ytd_actual_cents"] != 0 or account["ytd_budget_cents"] != 0
            ),
            key=lambda account: str(account["code"]),
        )
    figures = [
        Figure(
            f"spent_ytd.{row['code']}",
            f"{row['name']}, spent in the year so far",
            amount(row["ytd_actual_cents"]),
        )
        for row in rows
    ]
    if budgeted:
        figures += [
            Figure(
                f"budget_ytd.{row['code']}",
                f"{row['name']}, budget of the year so far",
                amount(row["ytd_budget_cents"]),
            )
            for row in rows
        ]
        figures += [
            Figure(
                f"over_ytd.{row['code']}",
                f"{row['name']}, over its budget of the year so far by",
                amount(row["ytd_actual_cents"] - row["ytd_budget_cents"]),
            )
            for row in rows
            if row["ytd_actual_cents"] - row["ytd_budget_cents"] > 0
        ]
    return figures, [Account(str(row["code"]), str(row["name"])) for row in rows]


@dataclass(frozen=True)
class _BillRow:
    """A bill as it is read, with what orders it among others."""

    id: UUID
    fund_code: str
    amount_cents: int
    invoice_date: datetime.date
    paid: bool
    bill: Bill

    @property
    def order(self) -> tuple[int, datetime.date, str, str, str]:
        """The larger amount first; among equal amounts the earlier
        invoice date, then the invoice number, then the vendor's name,
        both by code point, then the bill's id."""
        return (
            -self.amount_cents,
            self.invoice_date,
            self.bill.invoice_number,
            self.bill.vendor,
            str(self.id),
        )


def _bills(association_id: UUID, last_day: datetime.date) -> list[_BillRow]:
    """The one reading of the bills: every bill of the association dated on
    or before the month's last day, with whether it was paid by then. A
    bill is paid by a day when it has a payment dated on or before it, as
    the statement of unpaid bills reads it."""
    paid = VendorPayment.objects.filter(bill_id=OuterRef("pk"), paid_date__lte=last_day)
    rows = (
        VendorBill.objects.filter(
            association_id=association_id, invoice_date__lte=last_day
        )
        .annotate(paid_by_then=Exists(paid))
        .values_list(
            "id",
            "expense_account__fund__code",
            "expense_account__code",
            "expense_account__name",
            "vendor__name",
            "invoice_number",
            "invoice_date",
            "description",
            "amount_cents",
            "paid_by_then",
        )
    )
    return [
        _BillRow(
            id=bill_id,
            fund_code=fund_code,
            amount_cents=amount_cents,
            invoice_date=invoice_date,
            paid=paid_by_then,
            bill=Bill(
                account_code=account_code,
                account_name=account_name,
                vendor=vendor,
                invoice_number=invoice_number,
                invoice_date=invoice_date.isoformat(),
                description=description,
                amount=amount(amount_cents),
            ),
        )
        for (
            bill_id,
            fund_code,
            account_code,
            account_name,
            vendor,
            invoice_number,
            invoice_date,
            description,
            amount_cents,
            paid_by_then,
        ) in rows
    ]


def _largest_of_the_year(
    rows: Sequence[_BillRow], year_first_day: datetime.date, fund_codes: Sequence[str]
) -> list[Bill]:
    """For each expense account, its largest bills among those dated from
    the fiscal year's first day on: two, or the one. The accounts by fund
    in the summary's order and then by code."""
    by_account: dict[tuple[int, str], list[_BillRow]] = {}
    for row in rows:
        if row.invoice_date < year_first_day:
            continue
        fund_place = (
            fund_codes.index(row.fund_code)
            if row.fund_code in fund_codes
            else len(fund_codes)
        )
        by_account.setdefault((fund_place, row.bill.account_code), []).append(row)
    largest: list[Bill] = []
    for key in sorted(by_account):
        ordered = sorted(by_account[key], key=lambda row: row.order)
        largest += [row.bill for row in ordered[:LARGEST_BILLS]]
    return largest


def report_sheet(association_id: UUID, period: Period) -> Sheet:
    """The sheet of `period`, a closed month of the association. The
    company must be set. It reads, and changes nothing.

    Raises `packets.content.PacketContentError` for a month a packet could
    not be made of, as `build_content` does.
    """
    content = build_content(association_id, period)
    summary, income = content["summary"], content["income_statement"]
    budgeted = income["budget"] is not None
    account_figures, accounts = _account_figures(summary, income, budgeted)
    figures = [
        *_fund_figures(summary, budgeted),
        *_owner_and_vendor_figures(summary),
        *account_figures,
    ]
    rows = _bills(association_id, period.last_day)
    year_first_day = datetime.date.fromisoformat(
        f"{income['fiscal_year']['first_month']}-01"
    )
    waiting = sorted((row for row in rows if not row.paid), key=lambda row: row.order)
    return Sheet(
        figures=tuple(figures),
        accounts=tuple(accounts),
        largest_bills=tuple(
            _largest_of_the_year(
                rows, year_first_day, [fund["code"] for fund in summary["funds"]]
            )
        ),
        largest_waiting=waiting[0].bill if waiting else None,
    )


# --- The plan ------------------------------------------------------------------------


@dataclass(frozen=True)
class Item:
    """One item of a report's plan: what one statement must say."""

    kind: str
    figures: tuple[Figure, ...] = ()
    bills: tuple[Bill, ...] = ()
    # The account of an `over_budget` item; None for every other kind.
    account: Account | None = None

    @property
    def amounts(self) -> tuple[int, ...]:
        """The item's amounts, in cents: the values of its figures that are
        amounts, each without its sign, and the amounts of its bills."""
        return (
            *(
                abs(cents_of(figure.value))
                for figure in self.figures
                if not figure.is_count
            ),
            *(abs(cents_of(bill.amount)) for bill in self.bills),
        )


def well_over(sheet: Sheet) -> list[tuple[int, Account]]:
    """Every account that is well over its budget of the year so far, with
    how far over it is in cents: over by at least 1,000.00 and by at least
    half of the budget, which a budget of zero always is. Largest first, a
    tie going to the lower account code. None without a budget."""
    found: list[tuple[int, Account]] = []
    for account in sheet.accounts:
        over = sheet.figure(f"over_ytd.{account.code}")
        budget = sheet.figure(f"budget_ytd.{account.code}")
        if over is None or budget is None:
            continue
        over_cents = cents_of(over.value)
        if over_cents >= WELL_OVER_CENTS and over_cents * 2 >= cents_of(budget.value):
            found.append((over_cents, account))
    return sorted(found, key=lambda entry: (-entry[0], entry[1].code))


def report_plan(sheet: Sheet) -> tuple[Item, ...]:
    """The items of the report, in order. It reads only the sheet."""

    def named(*names: str) -> tuple[Figure, ...]:
        return tuple(
            figure
            for figure in (sheet.figure(name) for name in names)
            if figure is not None
        )

    def above_zero(name: str) -> bool:
        figure = sheet.figure(name)
        if figure is None:
            return False
        value = count_of(figure.value) if figure.is_count else cents_of(figure.value)
        return value > 0

    items = [
        # 1. Cash: every fund's.
        Item(
            CASH,
            tuple(
                figure for figure in sheet.figures if figure.name.startswith("cash.")
            ),
        ),
        # 2. The result, against the budget when there is one.
        Item(
            RESULT,
            named(
                f"result_month.{OPERATING}",
                f"result_ytd.{OPERATING}",
                f"budget_result_ytd.{OPERATING}",
                f"ahead_ytd.{OPERATING}",
                f"behind_ytd.{OPERATING}",
            ),
        ),
    ]
    # 3. Up to three accounts well over, with their largest bills.
    for _, account in well_over(sheet)[:MAX_OVER_BUDGET]:
        items.append(
            Item(
                OVER_BUDGET,
                named(
                    f"spent_ytd.{account.code}",
                    f"budget_ytd.{account.code}",
                    f"over_ytd.{account.code}",
                ),
                tuple(
                    bill
                    for bill in sheet.largest_bills
                    if bill.account_code == account.code
                ),
                account,
            )
        )
    # 4. The owners: always there, with no figure when no home owes.
    owners: tuple[Figure, ...] = ()
    if above_zero("owners.units_owing"):
        owners = named("owners.units_owing", "owners.owed")
        if above_zero("owners.over_90"):
            owners += named("owners.over_90")
    items.append(Item(OWNERS, owners))
    # 5. The bills that wait, when a vendor is owed.
    if above_zero("vendors.vendors_owed"):
        waiting = named("vendors.vendors_owed", "vendors.owed")
        if above_zero("vendors.over_90"):
            waiting += named("vendors.over_90")
        items.append(
            Item(
                BILLS_WAITING,
                waiting,
                () if sheet.largest_waiting is None else (sheet.largest_waiting,),
            )
        )
    return tuple(items)
