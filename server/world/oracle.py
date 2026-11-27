"""What an association's books should show, computed from world.json and
events.jsonl alone.

This is the independent half of the month-close proof. It imports nothing
from the ledger, the action layer or the database, and shares no code with
the replay: a mistake in the commands and the same mistake here would cancel
out. Every figure below is written from the table "The balances" in
docs/specs/m1-4-replay-close.md, from "Replay, oracle and `verify_ledger`"
in docs/specs/m1-6-vendor-payments.md and from "Replay, `reconcile_month`,
oracle and `verify_ledger`" in docs/specs/m1-7-bank-reconciliation.md, not
from the commands.

It relies on one property of the event file: it is sorted by date, then
type, so on any day a unit's assessment is billed before its payment is
recorded. A unit then never owes and is in credit at once, and what it owes
or has in credit is its assessments less its payments.

A vendor's bill is approved by one staff member and paid by another. A
payment takes its amount out of the cash of the account the event names and
off what the vendor is owed in that fund.

A reserve transfer moves its amount from the operating account to the
reserve account and off what the operating fund owes the reserve fund. A
fee the bank took lowers operating cash and is an expense; interest the
bank paid raises reserve cash and is income.

The bank's side is computed here as well, for each of the two accounts: the
month's statement as the file gives it, the books' balance, the owners'
payments that have not reached the bank, and the vendors' payments that
have not left it. What has reached the bank is decided by an identifier
built here from the payment, and looked for among the bank's lines: never
by a field that says so.

A year end is computed here too, from the calendar alone. The fiscal year
of every association of the world is the calendar year, and every year that
ended before the day the books are computed for is taken to be closed:
nothing is read from anywhere to decide it. What such a year earned and
spent is then no longer in the revenue and expense accounts. It is in the
balance of the fund that earned and spent it, as "Closing a year" and "The
first oracle" in docs/specs/m1-9-year-end.md have it. `expected_year_end`
gives the lines of the entry that closes one year, written out here from
the events of that year and from nothing the commands compute.
"""

import json
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

Json = dict[str, Any]

# The twelve vendor trades, each with an expense account of its own.
TRADES = (
    "landscaping",
    "pool",
    "janitorial",
    "pest_control",
    "plumbing",
    "electrical",
    "hvac",
    "general_handyman",
    "tree_service",
    "roofing",
    "painting",
    "paving",
)

# One approval and one payment of a bill, as `Expected` lists them.
Approval = tuple[str, str, str, str]
VendorPayment = tuple[str, str, str, int, str, int | None, str | None, str, str]
# One reserve transfer: (date, amount_cents, made_by).
Transfer = tuple[str, int, str]
# One payment to a vendor that has not reached the bank: (kind, identifier,
# amount_cents). The kind is `check` or `ach`; the identifier is the check
# number in decimal or the bank transfer's reference. Both are strings.
Outstanding = tuple[str, str, int]

# The two bank accounts, and the cash account each stands behind.
BANK_ACCOUNTS = {"operating": "operating_cash", "reserve": "reserve_cash"}

# The three trades the reserve fund pays. The other nine are paid by the
# operating fund.
RESERVE_TRADES = ("roofing", "painting", "paving")
# The sixteen revenue and expense roles, each with the fund it belongs to:
# what a year end carries into that fund's balance.
RESULT_FUNDS: dict[str, str] = {
    "operating_assessment_revenue": "operating",
    "expense_bank_fees": "operating",
    "reserve_assessment_revenue": "reserve",
    "reserve_interest_income": "reserve",
    **{
        f"expense_{trade}": "reserve" if trade in RESERVE_TRADES else "operating"
        for trade in TRADES
    },
}
# The account that holds each fund's balance.
FUND_BALANCE_ROLES = {
    "operating": "operating_fund_balance",
    "reserve": "reserve_fund_balance",
}


@dataclass(frozen=True)
class BankExpected:
    """What one bank account should show for the month that ends on the
    day the books are computed for."""

    # The statement of that month, as its `bank_statement` event gives it.
    # None, all three, when the day is not the last of its month: the
    # statement is dated the month's last day.
    opening_balance_cents: int | None
    closing_balance_cents: int | None
    line_count: int | None
    # The books' balance of the account's cash account.
    ledger_balance_cents: int
    # The owners' payments that no deposit line dated by the day holds.
    deposits_in_transit_cents: int
    # The vendors' payments from this account that no check or ACH line
    # dated by the day holds, sorted by kind and then identifier.
    outstanding_payments: list[Outstanding]


@dataclass(frozen=True)
class Expected:
    """What the books of one association should show as of a date."""

    # Signed cents for each of the 26 account roles: positive is a debit.
    balances: dict[str, int]
    # (unit key, period, due_date, amount_cents, reserve_cents), sorted.
    charges: list[tuple[str, str, str, int, int]]
    # (unit key, date, amount_cents, method), sorted.
    payments: list[tuple[str, str, int, str]]
    # (vendor key, invoice_number, date, amount_cents, trade), sorted.
    bills: list[tuple[str, str, str, int, str]]
    # (vendor key, invoice_number, date, approved_by), sorted: the approval
    # of a bill, the day it counts from and the staff key that gave it.
    approvals: list[Approval]
    # (vendor key, invoice_number, date, amount_cents, method, check_number,
    # reference, account, paid_by), sorted: the payment of a bill. A check
    # has a number and no reference, a bank transfer a reference and no
    # number; `account` is `operating` or `reserve`. A bill is paid once,
    # so two rows differ in their first two places and sorting never
    # compares a number or a reference with a null.
    vendor_payments: list[VendorPayment]
    # For every unit of the association: its assessments less its payments.
    # Positive is what it owes, negative what it has in credit.
    unit_balances: dict[str, int]
    # For each vendor with an invoice: its invoices less the payments made
    # to it, which is what it is still owed.
    vendor_payables: dict[str, int]
    # (date, amount_cents, made_by), sorted: the transfers from the
    # operating account to the reserve account, each with the staff key
    # that made it.
    transfers: list[Transfer]
    # The bank's side, for `operating` and for `reserve`.
    bank: dict[str, BankExpected]


def read_events(path: Path) -> Iterator[Json]:
    """Every event of events.jsonl, in file order."""
    with path.open(encoding="ascii") as file:
        for line in file:
            yield json.loads(line)


def _results(event: Json) -> Iterator[tuple[str, int]]:
    """What one event earns or spends, as (role, signed cents) with a debit
    positive: an assessment is revenue of the operating fund for its
    operating share and of the reserve fund for its reserve share, a
    vendor's invoice an expense of its trade, a fee the bank took an
    expense, and interest the bank paid revenue. Every other event earns
    and spends nothing."""
    kind = event["type"]
    if kind == "assessment_due":
        reserve = event["reserve_cents"]
        yield "operating_assessment_revenue", reserve - event["amount_cents"]
        yield "reserve_assessment_revenue", -reserve
    elif kind == "vendor_invoice_received":
        yield f"expense_{event['trade']}", event["amount_cents"]
    elif kind == "bank_transaction":
        if event["kind"] == "fee":
            yield "expense_bank_fees", event["amount_cents"]
        elif event["kind"] == "interest":
            yield "reserve_interest_income", -event["amount_cents"]


def expected(
    world: Json, events: Iterable[Json], association_key: str, through: date
) -> Expected:
    """What the association's books should show once every one of its events
    dated on or before `through` has been recorded, its bank statements
    taken in and the fees and interest on them recorded, and every fiscal
    year that ended before `through` closed. Events of other associations,
    later events and events that are not about money are passed over.

    The fiscal year is the calendar year. What the years before the year of
    `through` earned and spent is not in the revenue and expense balances:
    it is in the balance of its fund. For a `through` in the first year of
    the events nothing is before the year, and every balance is as it adds
    up from the first event."""
    association = next(
        entry for entry in world["associations"] if entry["key"] == association_key
    )
    opening_operating = association["opening_operating_cash_cents"]
    opening_reserve = association["opening_reserve_cash_cents"]
    last_day = through.isoformat()

    unit_balances = {
        unit["key"]: 0
        for unit in world["units"]
        if unit["association"] == association_key
    }
    charges: list[tuple[str, str, str, int, int]] = []
    payments: list[tuple[str, str, int, str]] = []
    bills: list[tuple[str, str, str, int, str]] = []
    approvals: list[Approval] = []
    vendor_payments: list[VendorPayment] = []
    vendor_payables: dict[str, int] = {}
    paid = billed_to_operations = billed_to_reserve = 0
    invoiced_by_trade = dict.fromkeys(TRADES, 0)
    invoiced_by_fund = {"operating": 0, "reserve": 0}
    # What was paid to vendors out of each of the two cash accounts.
    paid_out = {"operating": 0, "reserve": 0}
    transfers: list[Transfer] = []
    transferred = fees = interest = 0
    # The bank's lines dated by the day, as (account, kind, reference), and
    # the month's statement of each account.
    at_bank: set[tuple[str, str, str]] = set()
    statements: dict[str, Json] = {}
    month = last_day[:7]
    # The first day of the year of `through`, and what each revenue and
    # expense role holds from the events dated before it: the years that
    # are closed.
    year_start = f"{through.year:04d}-01-01"
    closed = dict.fromkeys(RESULT_FUNDS, 0)

    for event in events:
        # Dates are written YYYY-MM-DD, so they compare as text.
        if event["association"] != association_key or event["date"] > last_day:
            continue
        if event["date"] < year_start:
            for role, cents in _results(event):
                closed[role] += cents
        kind = event["type"]
        if kind == "assessment_due":
            amount, reserve = event["amount_cents"], event["reserve_cents"]
            charges.append(
                (event["unit"], event["period"], event["due_date"], amount, reserve)
            )
            unit_balances[event["unit"]] += amount
            billed_to_reserve += reserve
            billed_to_operations += amount - reserve
        elif kind == "payment_received":
            amount = event["amount_cents"]
            payments.append((event["unit"], event["date"], amount, event["method"]))
            unit_balances[event["unit"]] -= amount
            paid += amount
        elif kind == "vendor_invoice_received":
            amount, vendor = event["amount_cents"], event["vendor"]
            bills.append(
                (vendor, event["invoice_number"], event["date"], amount, event["trade"])
            )
            vendor_payables[vendor] = vendor_payables.get(vendor, 0) + amount
            invoiced_by_trade[event["trade"]] += amount
            invoiced_by_fund[event["fund"]] += amount
        elif kind == "vendor_bill_approved":
            approvals.append(
                (
                    event["vendor"],
                    event["invoice_number"],
                    event["date"],
                    event["approved_by"],
                )
            )
        elif kind == "vendor_payment_issued":
            amount, vendor = event["amount_cents"], event["vendor"]
            vendor_payments.append(
                (
                    vendor,
                    event["invoice_number"],
                    event["date"],
                    amount,
                    event["method"],
                    event["check_number"],
                    event["reference"],
                    event["account"],
                    event["paid_by"],
                )
            )
            vendor_payables[vendor] = vendor_payables.get(vendor, 0) - amount
            paid_out[event["account"]] += amount
        elif kind == "reserve_transfer":
            amount = event["amount_cents"]
            transfers.append((event["date"], amount, event["made_by"]))
            transferred += amount
        elif kind == "bank_transaction":
            at_bank.add((event["account"], event["kind"], event["reference"]))
            if event["kind"] == "fee":
                fees += event["amount_cents"]
            elif event["kind"] == "interest":
                interest += event["amount_cents"]
        elif kind == "bank_statement" and event["period"] == month:
            statements[event["account"]] = event

    balances = {
        # Each cash account is lowered, and what that fund owes its vendors
        # with it, by the payments made from the account. A transfer moves
        # cash from the operating account to the reserve account; a fee
        # comes out of the first and interest goes into the second.
        "operating_cash": (
            opening_operating + paid - paid_out["operating"] - transferred - fees
        ),
        "reserve_cash": opening_reserve - paid_out["reserve"] + transferred + interest,
        "assessments_receivable": sum(max(b, 0) for b in unit_balances.values()),
        "prepaid_assessments": -sum(max(-b, 0) for b in unit_balances.values()),
        # What the operating fund owes the reserve fund: the reserve share
        # billed, less what has been transferred.
        "due_to_reserve": transferred - billed_to_reserve,
        "due_from_operating": billed_to_reserve - transferred,
        "expense_bank_fees": fees,
        "reserve_interest_income": -interest,
        "operating_assessment_revenue": -billed_to_operations,
        "reserve_assessment_revenue": -billed_to_reserve,
        "operating_payable": paid_out["operating"] - invoiced_by_fund["operating"],
        "reserve_payable": paid_out["reserve"] - invoiced_by_fund["reserve"],
        "operating_fund_balance": -opening_operating,
        "reserve_fund_balance": -opening_reserve,
        **{f"expense_{trade}": cents for trade, cents in invoiced_by_trade.items()},
    }
    # The year end. What the closed years earned and spent leaves the
    # revenue and expense accounts and goes, with its sign, into the balance
    # of its fund: revenue raises the fund's credit balance and an expense
    # lowers it.
    for role, cents in closed.items():
        balances[role] -= cents
        balances[FUND_BALANCE_ROLES[RESULT_FUNDS[role]]] += cents

    # The bank's side. An owner's payment has reached the bank when the
    # operating account has a deposit line for its day and method; a
    # vendor's payment when its own account has a line for its check
    # number or its reference. Only lines dated by the day count.
    in_transit = sum(
        amount
        for _, received, amount, method in payments
        if ("operating", "deposit", f"DEP-{method}-{received}") not in at_bank
    )
    outstanding: dict[str, list[Outstanding]] = {"operating": [], "reserve": []}
    for _, _, _, amount, method, check_number, reference, account, _ in vendor_payments:
        identifier = str(check_number) if method == "check" else str(reference)
        if (account, method, identifier) not in at_bank:
            outstanding[account].append((method, identifier, amount))
    bank = {}
    for account, cash_role in BANK_ACCOUNTS.items():
        statement = statements.get(account, {})
        bank[account] = BankExpected(
            opening_balance_cents=statement.get("opening_balance_cents"),
            closing_balance_cents=statement.get("closing_balance_cents"),
            line_count=statement.get("line_count"),
            ledger_balance_cents=balances[cash_role],
            deposits_in_transit_cents=in_transit if account == "operating" else 0,
            outstanding_payments=sorted(outstanding[account]),
        )
    return Expected(
        balances=balances,
        charges=sorted(charges),
        payments=sorted(payments),
        bills=sorted(bills),
        approvals=sorted(approvals),
        vendor_payments=sorted(vendor_payments),
        unit_balances=unit_balances,
        vendor_payables=vendor_payables,
        transfers=sorted(transfers),
        bank=bank,
    )


def expected_year_end(
    world: Json, events: Iterable[Json], association_key: str, year: int
) -> dict[str, int]:
    """The lines the entry that closes the calendar year `year` of the
    association should have, as signed cents by account role with a debit
    positive, and with no role whose amount is zero.

    Each revenue and expense role gets the opposite of what the events
    dated in that year give it, which brings the account to zero. Each of
    the two fund balance roles gets what brings its own fund's lines to
    zero: the year's revenue less its expenses as a credit, or a loss as a
    debit. Only the events of that one year are read: the years before it
    were closed by entries of their own."""
    # The association must be one of the world's, as `expected` requires.
    next(entry for entry in world["associations"] if entry["key"] == association_key)
    first_day, last_day = f"{year:04d}-01-01", f"{year:04d}-12-31"
    earned_and_spent = dict.fromkeys(RESULT_FUNDS, 0)
    for event in events:
        # Dates are written YYYY-MM-DD, so they compare as text.
        if event["association"] != association_key:
            continue
        if not first_day <= event["date"] <= last_day:
            continue
        for role, cents in _results(event):
            earned_and_spent[role] += cents
    lines = {role: -cents for role, cents in earned_and_spent.items() if cents}
    for fund, balance_role in FUND_BALANCE_ROLES.items():
        # The fund's lines so far sum to the opposite of this, so this is
        # what brings them to zero.
        carried = sum(
            cents
            for role, cents in earned_and_spent.items()
            if RESULT_FUNDS[role] == fund
        )
        if carried:
            lines[balance_role] = carried
    return lines
