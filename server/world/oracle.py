"""What an association's books should show, computed from world.json and
events.jsonl alone.

This is the independent half of the month-close proof. It imports nothing
from the ledger, the action layer or the database, and shares no code with
the replay: a mistake in the commands and the same mistake here would cancel
out. Every figure below is written from the table "The balances" in
docs/specs/m1-4-replay-close.md and from "Replay, oracle and
`verify_ledger`" in docs/specs/m1-6-vendor-payments.md, not from the
commands.

It relies on one property of the event file: it is sorted by date, then
type, so on any day a unit's assessment is billed before its payment is
recorded. A unit then never owes and is in credit at once, and what it owes
or has in credit is its assessments less its payments.

A vendor's bill is approved by one staff member and paid by another. A
payment takes its amount out of the cash of the account the event names and
off what the vendor is owed in that fund. The reserve transfer, the bank's
lines and its statements are passed over: nothing here moves cash between
the funds.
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


@dataclass(frozen=True)
class Expected:
    """What the books of one association should show as of a date."""

    # Signed cents for each of the 24 account roles: positive is a debit.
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


def read_events(path: Path) -> Iterator[Json]:
    """Every event of events.jsonl, in file order."""
    with path.open(encoding="ascii") as file:
        for line in file:
            yield json.loads(line)


def expected(
    world: Json, events: Iterable[Json], association_key: str, through: date
) -> Expected:
    """What the association's books should show once every one of its events
    dated on or before `through` has been recorded. Events of other
    associations, later events, events that are not about money, and the
    reserve transfer and the bank's own events are passed over."""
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

    for event in events:
        # Dates are written YYYY-MM-DD, so they compare as text.
        if event["association"] != association_key or event["date"] > last_day:
            continue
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

    balances = {
        # Each cash account is lowered, and what that fund owes its vendors
        # with it, by the payments made from the account.
        "operating_cash": opening_operating + paid - paid_out["operating"],
        "reserve_cash": opening_reserve - paid_out["reserve"],
        "assessments_receivable": sum(max(b, 0) for b in unit_balances.values()),
        "prepaid_assessments": -sum(max(-b, 0) for b in unit_balances.values()),
        "due_to_reserve": -billed_to_reserve,
        "due_from_operating": billed_to_reserve,
        "operating_assessment_revenue": -billed_to_operations,
        "reserve_assessment_revenue": -billed_to_reserve,
        "operating_payable": paid_out["operating"] - invoiced_by_fund["operating"],
        "reserve_payable": paid_out["reserve"] - invoiced_by_fund["reserve"],
        "operating_fund_balance": -opening_operating,
        "reserve_fund_balance": -opening_reserve,
        **{f"expense_{trade}": cents for trade, cents in invoiced_by_trade.items()},
    }
    return Expected(
        balances=balances,
        charges=sorted(charges),
        payments=sorted(payments),
        bills=sorted(bills),
        approvals=sorted(approvals),
        vendor_payments=sorted(vendor_payments),
        unit_balances=unit_balances,
        vendor_payables=vendor_payables,
    )
