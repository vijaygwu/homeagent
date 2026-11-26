"""The oracle: what the books should show, from the files alone. Every
expected figure here is written out by hand (L4-14 and the unit layer of the
child 4 spec)."""

import ast
import datetime
from pathlib import Path
from typing import Any

import pytest

from world import oracle
from world.generator import EVENTS_FILE, dump_line
from world.oracle import BankExpected, Expected, expected, read_events
from world.tests.conftest import Written

SERVER_ROOT = Path(__file__).resolve().parents[2]

# A hand-written world: one association of two units, and a second
# association whose events must be passed over.
WORLD: dict[str, Any] = {
    "associations": [
        {
            "key": "assoc-001",
            "opening_operating_cash_cents": 50_000,
            "opening_reserve_cash_cents": 90_000,
        },
        {
            "key": "assoc-002",
            "opening_operating_cash_cents": 7,
            "opening_reserve_cash_cents": 9,
        },
    ],
    "units": [
        {"key": "unit-001-0001", "association": "assoc-001"},
        {"key": "unit-001-0002", "association": "assoc-001"},
        {"key": "unit-002-0001", "association": "assoc-002"},
    ],
}


def _assessment(seq: int, day: str, unit: str, period: str) -> dict[str, Any]:
    return {
        "type": "assessment_due",
        "seq": seq,
        "date": day,
        "due_date": day,
        "association": f"assoc-{unit[5:8]}",
        "unit": unit,
        "period": period,
        "amount_cents": 10_000,
        "reserve_cents": 2_500,
    }


def _payment(seq: int, day: str, unit: str, cents: int, method: str) -> dict[str, Any]:
    return {
        "type": "payment_received",
        "seq": seq,
        "date": day,
        "association": f"assoc-{unit[5:8]}",
        "unit": unit,
        "amount_cents": cents,
        "method": method,
        "applies_to_period": "2025-01",
    }


def _invoice(
    seq: int, day: str, vendor: str, number: str, trade: str, fund: str, cents: int
) -> dict[str, Any]:
    return {
        "type": "vendor_invoice_received",
        "seq": seq,
        "date": day,
        "association": "assoc-001",
        "vendor": vendor,
        "invoice_number": number,
        "trade": trade,
        "fund": fund,
        "weight": 999_999,
        "description": "Work done",
        "amount_cents": cents,
    }


# In file order: by date, then type. For assoc-001 through 2025-02-01: three
# assessments, three payments and two invoices.
EVENTS: list[dict[str, Any]] = [
    _assessment(1, "2025-01-01", "unit-001-0001", "2025-01"),
    _assessment(2, "2025-01-01", "unit-001-0002", "2025-01"),
    _assessment(3, "2025-01-01", "unit-002-0001", "2025-01"),
    _payment(1, "2025-01-01", "unit-001-0001", 10_000, "ach"),
    _payment(2, "2025-01-01", "unit-002-0001", 10_000, "ach"),
    _invoice(
        1,
        "2025-01-05",
        "vendor-001",
        "INV-vendor-001-00001",
        "plumbing",
        "operating",
        3_000,
    ),
    {
        "type": "service_request",
        "seq": 1,
        "date": "2025-01-14",
        "association": "assoc-001",
        "unit": "unit-001-0001",
        "channel": "email",
        "category": "billing",
        "text": "Did my payment arrive?",
    },
    _payment(3, "2025-01-20", "unit-001-0001", 12_000, "check"),
    _invoice(
        2,
        "2025-01-25",
        "vendor-002",
        "INV-vendor-002-00001",
        "roofing",
        "reserve",
        7_000,
    ),
    _payment(4, "2025-01-28", "unit-001-0002", 4_000, "card"),
    _assessment(4, "2025-02-01", "unit-001-0001", "2025-02"),
    # After 2025-02-01: no part of the figures below.
    _payment(5, "2025-02-02", "unit-001-0002", 6_000, "ach"),
    _invoice(
        3,
        "2025-02-03",
        "vendor-001",
        "INV-vendor-001-00002",
        "plumbing",
        "operating",
        1_000,
    ),
]

EXPENSE_ROLES = [
    "expense_landscaping",
    "expense_pool",
    "expense_janitorial",
    "expense_pest_control",
    "expense_plumbing",
    "expense_electrical",
    "expense_hvac",
    "expense_general_handyman",
    "expense_tree_service",
    "expense_roofing",
    "expense_painting",
    "expense_paving",
]


def test_the_oracle_on_a_hand_written_world() -> None:
    """Two units, three assessments, three payments and two invoices give
    exactly the balances, documents, unit balances and vendor payables
    written out here. The file holds no transfer and no line of a bank, so
    nothing moves between the funds, the two accounts child 7 adds are at
    zero, there is no statement, and every owner payment is in transit."""
    found = expected(WORLD, EVENTS, "assoc-001", datetime.date(2025, 2, 1))

    assert found == Expected(
        balances={
            # 50,000 opening and payments of 10,000, 12,000 and 4,000.
            "operating_cash": 76_000,
            "reserve_cash": 90_000,
            "expense_bank_fees": 0,
            "reserve_interest_income": 0,
            # The second unit was billed 10,000 and paid 4,000.
            "assessments_receivable": 6_000,
            # The first unit was billed 20,000 and paid 22,000.
            "prepaid_assessments": -2_000,
            # Three assessments with a reserve share of 2,500 each.
            "due_to_reserve": -7_500,
            "due_from_operating": 7_500,
            "operating_assessment_revenue": -22_500,
            "reserve_assessment_revenue": -7_500,
            "operating_payable": -3_000,
            "reserve_payable": -7_000,
            "operating_fund_balance": -50_000,
            "reserve_fund_balance": -90_000,
            **dict.fromkeys(EXPENSE_ROLES, 0),
            "expense_plumbing": 3_000,
            "expense_roofing": 7_000,
        },
        charges=[
            ("unit-001-0001", "2025-01", "2025-01-01", 10_000, 2_500),
            ("unit-001-0001", "2025-02", "2025-02-01", 10_000, 2_500),
            ("unit-001-0002", "2025-01", "2025-01-01", 10_000, 2_500),
        ],
        payments=[
            ("unit-001-0001", "2025-01-01", 10_000, "ach"),
            ("unit-001-0001", "2025-01-20", 12_000, "check"),
            ("unit-001-0002", "2025-01-28", 4_000, "card"),
        ],
        bills=[
            ("vendor-001", "INV-vendor-001-00001", "2025-01-05", 3_000, "plumbing"),
            ("vendor-002", "INV-vendor-002-00001", "2025-01-25", 7_000, "roofing"),
        ],
        approvals=[],
        vendor_payments=[],
        unit_balances={"unit-001-0001": -2_000, "unit-001-0002": 6_000},
        vendor_payables={"vendor-001": 3_000, "vendor-002": 7_000},
        transfers=[],
        bank={
            # No statement, and no deposit line: the three payments, 26,000
            # in all, have not reached the bank.
            "operating": BankExpected(None, None, None, 76_000, 26_000, []),
            "reserve": BankExpected(None, None, None, 90_000, 0, []),
        },
    )
    assert len(found.balances) == 26
    assert sum(found.balances.values()) == 0


def _approval(
    seq: int, day: str, vendor: str, number: str, by: str, association: str
) -> dict[str, Any]:
    return {
        "type": "vendor_bill_approved",
        "seq": seq,
        "date": day,
        "association": association,
        "vendor": vendor,
        "invoice_number": number,
        "approved_by": by,
    }


def _vendor_payment(
    seq: int,
    day: str,
    vendor: str,
    number: str,
    account: str,
    cents: int,
    check_number: int | None,
    reference: str | None,
    association: str = "assoc-001",
) -> dict[str, Any]:
    return {
        "type": "vendor_payment_issued",
        "seq": seq,
        "date": day,
        "association": association,
        "vendor": vendor,
        "invoice_number": number,
        "account": account,
        "amount_cents": cents,
        "method": "check" if reference is None else "ach",
        "check_number": check_number,
        "reference": reference,
        "paid_by": "staff-accountant-1",
    }


# The hand-written events with the approvals and the payments of the two
# January invoices added. Through 2025-02-01 both bills are approved and the
# reserve one is paid, by bank transfer. The operating one is paid the day
# after, by check. In file order the second vendor's approval and payment
# come first, so a list that is not sorted shows. The last two events are
# the other association's.
PAID_EVENTS: list[dict[str, Any]] = sorted(
    [
        *EVENTS,
        _approval(
            1,
            "2025-01-26",
            "vendor-002",
            "INV-vendor-002-00001",
            "staff-manager-2",
            "assoc-001",
        ),
        _approval(
            2,
            "2025-01-27",
            "vendor-001",
            "INV-vendor-001-00001",
            "staff-manager-1",
            "assoc-001",
        ),
        _vendor_payment(
            1,
            "2025-01-28",
            "vendor-002",
            "INV-vendor-002-00001",
            "reserve",
            7_000,
            None,
            "ACH-000001",
        ),
        _vendor_payment(
            2,
            "2025-02-02",
            "vendor-001",
            "INV-vendor-001-00001",
            "operating",
            3_000,
            1001,
            None,
        ),
        _approval(
            3,
            "2025-01-08",
            "vendor-003",
            "INV-vendor-003-00001",
            "staff-manager-1",
            "assoc-002",
        ),
        _vendor_payment(
            3,
            "2025-01-09",
            "vendor-003",
            "INV-vendor-003-00001",
            "operating",
            5,
            5001,
            None,
            association="assoc-002",
        ),
    ],
    key=lambda event: (event["date"], event["type"], event["association"]),
)


def test_the_oracle_on_a_hand_written_world_with_an_approval_and_a_payment() -> None:
    """A bill approved and paid by bank transfer from the reserve account,
    and a bill approved and not yet paid: the payment lowers that account's
    cash and what the fund owes its vendor, and nothing else; the approvals
    and the payment are listed in sorted order with the staff key each
    event names; and the other association's approval and payment are
    passed over."""
    without = expected(WORLD, EVENTS, "assoc-001", datetime.date(2025, 2, 1))
    found = expected(WORLD, PAID_EVENTS, "assoc-001", datetime.date(2025, 2, 1))

    # Sorted by vendor, not in the order the bills were approved.
    assert found.approvals == [
        ("vendor-001", "INV-vendor-001-00001", "2025-01-27", "staff-manager-1"),
        ("vendor-002", "INV-vendor-002-00001", "2025-01-26", "staff-manager-2"),
    ]
    assert found.vendor_payments == [
        (
            "vendor-002",
            "INV-vendor-002-00001",
            "2025-01-28",
            7_000,
            "ach",
            None,
            "ACH-000001",
            "reserve",
            "staff-accountant-1",
        )
    ]
    # 90,000 of reserve cash less the 7,000 paid, and nothing left owed in
    # the reserve fund. The operating fund is as it was.
    assert (
        found.balances["operating_cash"],
        found.balances["operating_payable"],
        found.balances["reserve_cash"],
        found.balances["reserve_payable"],
    ) == (76_000, -3_000, 83_000, 0)
    assert found.vendor_payables == {"vendor-001": 3_000, "vendor-002": 0}
    # No other figure and no other document moves.
    changed = {"reserve_cash", "reserve_payable"}
    assert {
        role: cents for role, cents in found.balances.items() if role not in changed
    } == {
        role: cents for role, cents in without.balances.items() if role not in changed
    }
    assert (found.charges, found.payments, found.bills, found.unit_balances) == (
        without.charges,
        without.payments,
        without.bills,
        without.unit_balances,
    )
    assert len(found.balances) == 26
    assert sum(found.balances.values()) == 0

    # A day later the operating bill is paid by check, out of the operating
    # account, which has also received 6,000 from an owner that day. Both
    # vendors are owed nothing. The later payment is listed first: sorted by
    # vendor, not in the order the bills were paid.
    later = expected(WORLD, PAID_EVENTS, "assoc-001", datetime.date(2025, 2, 2))
    assert later.vendor_payments == [
        (
            "vendor-001",
            "INV-vendor-001-00001",
            "2025-02-02",
            3_000,
            "check",
            1001,
            None,
            "operating",
            "staff-accountant-1",
        ),
        *found.vendor_payments,
    ]
    assert later.approvals == found.approvals
    assert (
        later.balances["operating_cash"],
        later.balances["operating_payable"],
        later.balances["reserve_cash"],
        later.balances["reserve_payable"],
    ) == (79_000, 0, 83_000, 0)
    assert later.vendor_payables == {"vendor-001": 0, "vendor-002": 0}
    assert sum(later.balances.values()) == 0

    # The other association: its own approval and payment, and cash of 7
    # and 10,000 received, less the 5 paid.
    other = expected(WORLD, PAID_EVENTS, "assoc-002", datetime.date(2025, 2, 28))
    assert other.approvals == [
        ("vendor-003", "INV-vendor-003-00001", "2025-01-08", "staff-manager-1")
    ]
    assert [row[:4] for row in other.vendor_payments] == [
        ("vendor-003", "INV-vendor-003-00001", "2025-01-09", 5)
    ]
    assert other.balances["operating_cash"] == 10_002
    # It was never invoiced, so the vendor is 5 overpaid: the oracle adds up
    # what the file says and judges nothing.
    assert other.vendor_payables == {"vendor-003": -5}
    assert other.balances["operating_payable"] == 5

    # Before the first approval there is none, and no payment.
    before = expected(WORLD, PAID_EVENTS, "assoc-001", datetime.date(2025, 1, 25))
    assert (before.approvals, before.vendor_payments) == ([], [])
    # On the day of the first approval it is the only one.
    first_day = expected(WORLD, PAID_EVENTS, "assoc-001", datetime.date(2025, 1, 26))
    assert [row[0] for row in first_day.approvals] == ["vendor-002"]
    assert first_day.vendor_payments == []


def test_the_oracle_gives_the_january_figures_of_the_spec(full_world: Written) -> None:
    """For `assoc-001` of seed 1 at full scale through 2025-01-31 the oracle
    gives the January column of the trial balance under "What the founder
    should see" in docs/specs/m1-7-bank-reconciliation.md, to the cent, and
    the counts of bills, approvals and payments under the same heading in
    docs/specs/m1-6-vendor-payments.md (L6-19, L7-20). Since child 7 the
    month's reserve transfer, bank fee and interest are in the figures."""
    found = expected(
        full_world.world, full_world.events, "assoc-001", datetime.date(2025, 1, 31)
    )

    # The table, a debit as a positive figure. Bank fees are an expense of
    # the operating fund beside the nine trades.
    reserve_expenses = {"expense_roofing", "expense_painting", "expense_paving"}
    operating_expenses = [
        cents
        for role, cents in found.balances.items()
        if role.startswith("expense_") and role not in reserve_expenses
    ]
    assert {
        role: cents
        for role, cents in found.balances.items()
        if not role.startswith("expense_")
    } == {
        "operating_cash": 25_307_734,
        "assessments_receivable": 138_800,
        "operating_payable": -3_500_570,
        "prepaid_assessments": -6_870_600,
        "due_to_reserve": 0,
        "operating_fund_balance": -14_157_600,
        "operating_assessment_revenue": -7_078_800,
        "reserve_cash": 81_056_565,
        "due_from_operating": 0,
        "reserve_payable": -509_241,
        "reserve_fund_balance": -80_226_400,
        "reserve_assessment_revenue": -2_359_600,
        "reserve_interest_income": -254_471,
    }
    assert len(operating_expenses) == 10
    assert all(cents > 0 for cents in operating_expenses)
    assert found.balances["expense_bank_fees"] == 2_500
    assert sum(operating_expenses) == 6_158_536 + 2_500
    assert [found.balances[role] for role in sorted(reserve_expenses)] == [
        0,
        2_293_147,
        0,
    ]
    # Each fund's two columns add up to the table's totals.
    reserve_roles = {
        "reserve_cash",
        "due_from_operating",
        "reserve_payable",
        "reserve_fund_balance",
        "reserve_assessment_revenue",
        "reserve_interest_income",
        *reserve_expenses,
    }
    columns = {"operating": [0, 0], "reserve": [0, 0]}
    for role, cents in found.balances.items():
        fund = "reserve" if role in reserve_roles else "operating"
        columns[fund][0 if cents > 0 else 1] += abs(cents)
    assert columns == {
        "operating": [31_607_570, 31_607_570],
        "reserve": [83_349_712, 83_349_712],
    }

    # The paragraph under the table.
    assert (len(found.bills), len(found.approvals), len(found.vendor_payments)) == (
        42,
        37,
        21,
    )
    from_account = {
        account: [row[3] for row in found.vendor_payments if row[7] == account]
        for account in ("operating", "reserve")
    }
    assert (len(from_account["operating"]), sum(from_account["operating"])) == (
        19,
        2_657_966,
    )
    assert (len(from_account["reserve"]), sum(from_account["reserve"])) == (
        2,
        1_783_906,
    )
    checks = sorted(row[5] for row in found.vendor_payments if row[5] is not None)
    assert checks == [*range(1001, 1011), 5001]
    transfers = [row[6] for row in found.vendor_payments if row[6] is not None]
    assert len(transfers) == len(set(transfers)) == 10
    assert all(
        (row[4], row[5] is None, row[6] is None)
        in {("check", False, True), ("ach", True, False)}
        for row in found.vendor_payments
    )
    owed = [cents for cents in found.vendor_payables.values() if cents]
    assert (len(owed), sum(owed)) == (19, 4_009_811)
    assert min(found.vendor_payables.values()) == 0
    # The three commands of the set-up, and one command for each of these
    # and for the month's one transfer.
    assert found.transfers == [("2025-01-25", 2_359_600, "staff-accountant-1")]
    assert (
        3
        + len(found.charges)
        + len(found.payments)
        + len(found.bills)
        + len(found.approvals)
        + len(found.vendor_payments)
        + len(found.transfers)
    ) == 842


# The two tables under "What the founder should see" in
# docs/specs/m1-7-bank-reconciliation.md, in cents, written out from the
# spec: for each month the closing balance of each account, a debit as a
# positive figure, the sum of the nine expense accounts of the trades in
# the operating fund, the total of each side of each fund, and the four
# reconciliations.
SPEC_BALANCES = {
    "2025-01-31": {
        "operating_cash": 25_307_734,
        "assessments_receivable": 138_800,
        "operating_payable": -3_500_570,
        "prepaid_assessments": -6_870_600,
        "due_to_reserve": 0,
        "operating_fund_balance": -14_157_600,
        "operating_assessment_revenue": -7_078_800,
        "expense_bank_fees": 2_500,
        "reserve_cash": 81_056_565,
        "due_from_operating": 0,
        "reserve_payable": -509_241,
        "reserve_fund_balance": -80_226_400,
        "reserve_assessment_revenue": -2_359_600,
        "reserve_interest_income": -254_471,
        "expense_roofing": 0,
        "expense_painting": 0,
        "expense_paving": 2_293_147,
    },
    "2025-02-28": {
        "operating_cash": 26_403_293,
        "assessments_receivable": 173_500,
        "operating_payable": -3_886_565,
        "prepaid_assessments": -6_697_100,
        "due_to_reserve": 0,
        "operating_fund_balance": -14_157_600,
        "operating_assessment_revenue": -14_157_600,
        "expense_bank_fees": 5_000,
        "reserve_cash": 83_168_294,
        "due_from_operating": 0,
        "reserve_payable": 0,
        "reserve_fund_balance": -80_226_400,
        "reserve_assessment_revenue": -4_719_200,
        "reserve_interest_income": -515_841,
        "expense_roofing": 0,
        "expense_painting": 0,
        "expense_paving": 2_293_147,
    },
}
# (nine trade expenses of the operating fund, operating total of each side,
# reserve total of each side).
SPEC_TOTALS = {
    "2025-01-31": (6_158_536, 31_607_570, 83_349_712),
    "2025-02-28": (12_317_072, 38_898_865, 85_461_441),
}
# Per account: (statement closing, books, deposits in transit, outstanding
# payments, the kinds of the outstanding payments).
SPEC_RECONCILIATIONS = {
    "2025-01-31": {
        "operating": (25_323_637, 25_307_734, 763_400, 779_303, ["check"] * 4),
        "reserve": (81_468_842, 81_056_565, 0, 412_277, ["check"]),
    },
    "2025-02-28": {
        "operating": (
            26_327_634,
            26_403_293,
            1_249_200,
            1_173_541,
            ["ach", *["check"] * 6],
        ),
        "reserve": (83_677_535, 83_168_294, 0, 509_241, ["check"]),
    },
}
SPEC_COMMANDS = {"2025-01-31": 842, "2025-02-28": 1_507}
RESERVE_ROLES = {
    "reserve_cash",
    "due_from_operating",
    "reserve_payable",
    "reserve_fund_balance",
    "reserve_assessment_revenue",
    "reserve_interest_income",
    "expense_roofing",
    "expense_painting",
    "expense_paving",
}


@pytest.mark.parametrize("through", ["2025-01-31", "2025-02-28"])
def test_the_oracle_gives_both_tables_of_the_spec(
    full_world: Written, through: str
) -> None:
    """For `assoc-001` of seed 1 at full scale, through January and through
    February 2025, the oracle gives every figure of the two tables under
    "What the founder should see" in docs/specs/m1-7-bank-reconciliation.md,
    to the cent: the closing balance of each of the 26 accounts, the four
    reconciliations with the kinds of their outstanding payments, 842 and
    1,507 commands, and 5 units owing and 193 in credit at the end of
    February (L7-20)."""
    found = expected(
        full_world.world,
        full_world.events,
        "assoc-001",
        datetime.date.fromisoformat(through),
    )

    # The first table. Every account that is not one of the nine trades of
    # the operating fund is written out; those nine are given as a sum.
    trades = {
        role: cents
        for role, cents in found.balances.items()
        if role not in SPEC_BALANCES[through]
    }
    assert len(found.balances) == 26 and len(trades) == 9
    assert all(role.startswith("expense_") for role in trades)
    assert {
        role: cents for role, cents in found.balances.items() if role not in trades
    } == SPEC_BALANCES[through]
    trade_expenses, operating_total, reserve_total = SPEC_TOTALS[through]
    assert sum(trades.values()) == trade_expenses
    assert all(cents > 0 for cents in trades.values())
    columns = {"operating": [0, 0], "reserve": [0, 0]}
    for role, cents in found.balances.items():
        fund = "reserve" if role in RESERVE_ROLES else "operating"
        columns[fund][0 if cents > 0 else 1] += abs(cents)
    assert columns == {
        "operating": [operating_total, operating_total],
        "reserve": [reserve_total, reserve_total],
    }

    # The second table. In each row the statement's closing balance is the
    # books' balance, less the deposits in transit, plus the outstanding
    # payments.
    assert set(found.bank) == {"operating", "reserve"}
    for account, (
        closing,
        books,
        in_transit,
        outstanding,
        kinds,
    ) in SPEC_RECONCILIATIONS[through].items():
        bank = found.bank[account]
        assert (
            bank.closing_balance_cents,
            bank.ledger_balance_cents,
            bank.deposits_in_transit_cents,
            sum(cents for _, _, cents in bank.outstanding_payments),
            [kind for kind, _, _ in bank.outstanding_payments],
        ) == (closing, books, in_transit, outstanding, kinds), account
        assert closing == books - in_transit + outstanding
        assert bank.outstanding_payments == sorted(bank.outstanding_payments)
    # Each statement opens with what the one before it closed with, or with
    # the opening cash.
    opening = {
        "2025-01-31": {"operating": 14_157_600, "reserve": 80_226_400},
        "2025-02-28": {
            account: figures[0]
            for account, figures in SPEC_RECONCILIATIONS["2025-01-31"].items()
        },
    }[through]
    assert {
        account: bank.opening_balance_cents for account, bank in found.bank.items()
    } == opening

    # The sentences under the tables.
    assert (
        3
        + len(found.charges)
        + len(found.payments)
        + len(found.bills)
        + len(found.approvals)
        + len(found.vendor_payments)
        + len(found.transfers)
    ) == SPEC_COMMANDS[through]
    assert [cents for _, cents, _ in found.transfers] == [2_359_600] * (
        1 if through == "2025-01-31" else 2
    )
    if through == "2025-02-28":
        owing = sum(1 for cents in found.unit_balances.values() if cents > 0)
        in_credit = sum(1 for cents in found.unit_balances.values() if cents < 0)
        assert (owing, in_credit) == (5, 193)


# --- A hand-written world of two months, with a bank ---------------------------

BANK_WORLD: dict[str, Any] = {
    "associations": [
        {
            "key": "assoc-001",
            "opening_operating_cash_cents": 100_000,
            "opening_reserve_cash_cents": 50_000,
        },
        {
            "key": "assoc-002",
            "opening_operating_cash_cents": 7,
            "opening_reserve_cash_cents": 9,
        },
    ],
    "units": [
        {"key": "unit-001-0001", "association": "assoc-001"},
        {"key": "unit-001-0002", "association": "assoc-001"},
    ],
}


def _transfer(seq: int, day: str, cents: int) -> dict[str, Any]:
    return {
        "type": "reserve_transfer",
        "seq": seq,
        "date": day,
        "association": "assoc-001",
        "amount_cents": cents,
        "made_by": "staff-accountant-1",
    }


def _bank_line(
    seq: int,
    day: str,
    account: str,
    kind: str,
    cents: int,
    reference: str,
    association: str = "assoc-001",
) -> dict[str, Any]:
    coming_in = kind in ("deposit", "interest") or (
        kind == "transfer" and account == "reserve"
    )
    return {
        "type": "bank_transaction",
        "seq": seq,
        "date": day,
        "association": association,
        "account": account,
        "kind": kind,
        "direction": "in" if coming_in else "out",
        "amount_cents": cents,
        "reference": reference,
        "description": f"{kind} {reference}",
    }


def _statement(
    seq: int,
    period: str,
    last: int,
    account: str,
    opening: int,
    closing: int,
    lines: int,
) -> dict[str, Any]:
    return {
        "type": "bank_statement",
        "seq": seq,
        "date": f"{period}-{last}",
        "association": "assoc-001",
        "account": account,
        "period": period,
        "opening_balance_cents": opening,
        "closing_balance_cents": closing,
        "line_count": lines,
    }


def _due(seq: int, day: str, unit: str) -> dict[str, Any]:
    return _assessment(seq, day, unit, day[:7])


# Two months of one association, in file order: by date, then type. In
# January: both units are billed 10,000 with a reserve share of 2,500; the
# first pays by check on the 10th, which the bank shows on the 12th, and the
# second pays 6,000 by bank transfer on the 30th, which reaches the bank in
# February; a plumbing bill of 3,000 is paid by check 1001 on the 15th,
# which clears on the 20th, and a roofing bill of 7,000 from the reserve
# account by bank transfer on the 28th, which clears in February; 5,000 is
# moved to the reserve account on the 25th; the bank takes a fee of 25 and
# pays interest of 40. In February: both are billed again; the first pays
# by card on the 3rd, shown on the 5th, and the second pays 4,000 by check
# on the 27th, which is still on its way at the month's end; a plumbing
# bill of 1,000 is paid by check 1002 on the 20th, which has not cleared; a
# roofing bill of 500 is paid from the reserve account by that account's own
# check 1002 on the 21st, which clears on the 24th; 5,000 is moved again, as
# 3,000 and 2,000 on one day; the fee is 25 and the interest 41. The last
# line is another association's, on the last day of February.
BANK_EVENTS: list[dict[str, Any]] = [
    _due(1, "2025-01-01", "unit-001-0001"),
    _due(2, "2025-01-01", "unit-001-0002"),
    _invoice(1, "2025-01-05", "vendor-001", "INV-A", "plumbing", "operating", 3_000),
    _approval(1, "2025-01-06", "vendor-001", "INV-A", "staff-manager-1", "assoc-001"),
    _invoice(2, "2025-01-08", "vendor-002", "INV-B", "roofing", "reserve", 7_000),
    _approval(2, "2025-01-09", "vendor-002", "INV-B", "staff-manager-1", "assoc-001"),
    _payment(1, "2025-01-10", "unit-001-0001", 10_000, "check"),
    _bank_line(1, "2025-01-12", "operating", "deposit", 10_000, "DEP-check-2025-01-10"),
    _vendor_payment(
        1, "2025-01-15", "vendor-001", "INV-A", "operating", 3_000, 1001, None
    ),
    _bank_line(2, "2025-01-20", "operating", "check", 3_000, "1001"),
    _bank_line(3, "2025-01-25", "operating", "transfer", 5_000, "TRF-2025-01"),
    _bank_line(4, "2025-01-25", "reserve", "transfer", 5_000, "TRF-2025-01"),
    _transfer(1, "2025-01-25", 5_000),
    _vendor_payment(
        2, "2025-01-28", "vendor-002", "INV-B", "reserve", 7_000, None, "ACH-000001"
    ),
    _payment(2, "2025-01-30", "unit-001-0002", 6_000, "ach"),
    _statement(1, "2025-01", 31, "operating", 100_000, 101_975, 4),
    _statement(2, "2025-01", 31, "reserve", 50_000, 55_040, 2),
    _bank_line(5, "2025-01-31", "operating", "fee", 25, "FEE-2025-01"),
    _bank_line(6, "2025-01-31", "reserve", "interest", 40, "INT-2025-01"),
    _due(3, "2025-02-01", "unit-001-0001"),
    _due(4, "2025-02-01", "unit-001-0002"),
    _bank_line(7, "2025-02-01", "operating", "deposit", 6_000, "DEP-ach-2025-01-30"),
    _bank_line(8, "2025-02-01", "reserve", "ach", 7_000, "ACH-000001"),
    _payment(3, "2025-02-03", "unit-001-0001", 10_000, "card"),
    _bank_line(9, "2025-02-05", "operating", "deposit", 10_000, "DEP-card-2025-02-03"),
    _invoice(3, "2025-02-10", "vendor-001", "INV-C", "plumbing", "operating", 1_000),
    _approval(3, "2025-02-11", "vendor-001", "INV-C", "staff-manager-1", "assoc-001"),
    _invoice(4, "2025-02-12", "vendor-002", "INV-D", "roofing", "reserve", 500),
    _approval(4, "2025-02-13", "vendor-002", "INV-D", "staff-manager-1", "assoc-001"),
    _vendor_payment(
        3, "2025-02-20", "vendor-001", "INV-C", "operating", 1_000, 1002, None
    ),
    # The reserve account has a check 1002 of its own, which clears: it
    # must not make the operating account's check 1002 look cleared.
    _vendor_payment(4, "2025-02-21", "vendor-002", "INV-D", "reserve", 500, 1002, None),
    _bank_line(10, "2025-02-24", "reserve", "check", 500, "1002"),
    # Two transfers on one day, the larger first in the file.
    _bank_line(11, "2025-02-25", "operating", "transfer", 3_000, "TRF-2025-02-A"),
    _bank_line(12, "2025-02-25", "reserve", "transfer", 3_000, "TRF-2025-02-A"),
    _transfer(2, "2025-02-25", 3_000),
    _bank_line(13, "2025-02-25", "operating", "transfer", 2_000, "TRF-2025-02-B"),
    _bank_line(14, "2025-02-25", "reserve", "transfer", 2_000, "TRF-2025-02-B"),
    _transfer(3, "2025-02-25", 2_000),
    _payment(4, "2025-02-27", "unit-001-0002", 4_000, "check"),
    _statement(3, "2025-02", 28, "operating", 101_975, 112_950, 5),
    _statement(4, "2025-02", 28, "reserve", 55_040, 52_581, 5),
    _bank_line(15, "2025-02-28", "operating", "fee", 25, "FEE-2025-02"),
    _bank_line(16, "2025-02-28", "reserve", "interest", 41, "INT-2025-02"),
    # Another association's line with a reference of this one's: it must
    # not make the check of February look cleared.
    _bank_line(17, "2025-02-28", "operating", "check", 1_000, "1002", "assoc-002"),
]

APPROVALS = [
    ("vendor-001", "INV-A", "2025-01-06", "staff-manager-1"),
    ("vendor-001", "INV-C", "2025-02-11", "staff-manager-1"),
    ("vendor-002", "INV-B", "2025-01-09", "staff-manager-1"),
    ("vendor-002", "INV-D", "2025-02-13", "staff-manager-1"),
]
PAID_BY = "staff-accountant-1"
CHECK_1001 = (
    "vendor-001",
    "INV-A",
    "2025-01-15",
    3_000,
    "check",
    1001,
    None,
    "operating",
    PAID_BY,
)
CHECK_1002 = (
    "vendor-001",
    "INV-C",
    "2025-02-20",
    1_000,
    "check",
    1002,
    None,
    "operating",
    PAID_BY,
)
BY_TRANSFER = (
    "vendor-002",
    "INV-B",
    "2025-01-28",
    7_000,
    "ach",
    None,
    "ACH-000001",
    "reserve",
    PAID_BY,
)
RESERVE_CHECK_1002 = (
    "vendor-002",
    "INV-D",
    "2025-02-21",
    500,
    "check",
    1002,
    None,
    "reserve",
    PAID_BY,
)


def test_the_oracle_on_a_hand_written_world_of_two_months() -> None:
    """Two months of one association with a bank, every figure written out
    by hand: a transfer moves cash between the funds and clears what one
    owes the other, a fee and interest reach the books, each statement is
    the file's, and a payment is in transit or outstanding exactly while no
    line of the bank dated by the day holds it."""
    january = expected(BANK_WORLD, BANK_EVENTS, "assoc-001", datetime.date(2025, 1, 31))

    assert january == Expected(
        balances={
            # 100,000 and receipts of 10,000 and 6,000, less a check of
            # 3,000, a transfer of 5,000 and a fee of 25.
            "operating_cash": 107_975,
            # 50,000 and the transfer of 5,000 and interest of 40, less the
            # 7,000 paid for the roof.
            "reserve_cash": 48_040,
            # The second unit was billed 10,000 and paid 6,000.
            "assessments_receivable": 4_000,
            "prepaid_assessments": 0,
            # A reserve share of 5,000 was billed and 5,000 was moved.
            "due_to_reserve": 0,
            "due_from_operating": 0,
            "operating_assessment_revenue": -15_000,
            "reserve_assessment_revenue": -5_000,
            "operating_payable": 0,
            "reserve_payable": 0,
            "operating_fund_balance": -100_000,
            "reserve_fund_balance": -50_000,
            "expense_bank_fees": 25,
            "reserve_interest_income": -40,
            **dict.fromkeys(EXPENSE_ROLES, 0),
            "expense_plumbing": 3_000,
            "expense_roofing": 7_000,
        },
        charges=[
            ("unit-001-0001", "2025-01", "2025-01-01", 10_000, 2_500),
            ("unit-001-0002", "2025-01", "2025-01-01", 10_000, 2_500),
        ],
        payments=[
            ("unit-001-0001", "2025-01-10", 10_000, "check"),
            ("unit-001-0002", "2025-01-30", 6_000, "ach"),
        ],
        bills=[
            ("vendor-001", "INV-A", "2025-01-05", 3_000, "plumbing"),
            ("vendor-002", "INV-B", "2025-01-08", 7_000, "roofing"),
        ],
        approvals=[APPROVALS[0], APPROVALS[2]],
        vendor_payments=[CHECK_1001, BY_TRANSFER],
        unit_balances={"unit-001-0001": 0, "unit-001-0002": 4_000},
        vendor_payables={"vendor-001": 0, "vendor-002": 0},
        transfers=[("2025-01-25", 5_000, "staff-accountant-1")],
        bank={
            # 101,975 at the bank: the books' 107,975 less the 6,000 that
            # has not arrived.
            "operating": BankExpected(100_000, 101_975, 4, 107_975, 6_000, []),
            # 55,040 at the bank: the books' 48,040 and the 7,000 that has
            # not left.
            "reserve": BankExpected(
                50_000, 55_040, 2, 48_040, 0, [("ach", "ACH-000001", 7_000)]
            ),
        },
    )
    assert len(january.balances) == 26
    assert sum(january.balances.values()) == 0

    february = expected(
        BANK_WORLD, BANK_EVENTS, "assoc-001", datetime.date(2025, 2, 28)
    )
    assert february.balances == {
        **january.balances,
        # 107,975 and receipts of 10,000 and 4,000, less a check of 1,000,
        # a transfer of 5,000 and a fee of 25.
        "operating_cash": 115_950,
        # 48,040 and the transfers of 3,000 and 2,000 and interest of 41,
        # less the 500 paid for the roof.
        "reserve_cash": 52_581,
        # The second unit was billed 20,000 and has paid 10,000.
        "assessments_receivable": 10_000,
        "operating_assessment_revenue": -30_000,
        "reserve_assessment_revenue": -10_000,
        "expense_bank_fees": 50,
        "reserve_interest_income": -81,
        "expense_plumbing": 4_000,
        "expense_roofing": 7_500,
    }
    assert sum(february.balances.values()) == 0
    # Sorted by date and then amount: the two of February 25 are in the
    # file the other way round.
    assert february.transfers == [
        ("2025-01-25", 5_000, "staff-accountant-1"),
        ("2025-02-25", 2_000, "staff-accountant-1"),
        ("2025-02-25", 3_000, "staff-accountant-1"),
    ]
    assert february.approvals == APPROVALS
    assert february.vendor_payments == [
        CHECK_1001,
        CHECK_1002,
        BY_TRANSFER,
        RESERVE_CHECK_1002,
    ]
    assert february.unit_balances == {"unit-001-0001": 0, "unit-001-0002": 10_000}
    assert february.bank == {
        # The 4,000 of the 27th is in transit and check 1002 is
        # outstanding. The other association's line for a check 1002 is not
        # this one's, and neither is the reserve account's.
        "operating": BankExpected(
            101_975, 112_950, 5, 115_950, 4_000, [("check", "1002", 1_000)]
        ),
        # January's payment reached the bank on February 1, and the reserve
        # account's own check 1002 on the 24th.
        "reserve": BankExpected(55_040, 52_581, 5, 52_581, 0, []),
    }
    for bank in (*january.bank.values(), *february.bank.values()):
        assert bank.closing_balance_cents == (
            bank.ledger_balance_cents
            - bank.deposits_in_transit_cents
            + sum(cents for _, _, cents in bank.outstanding_payments)
        )

    # A day that is not the last of its month: no statement is dated by it.
    # On February 1 the deposit and the bank transfer of January have
    # reached the bank; the day before, they have not.
    first = expected(BANK_WORLD, BANK_EVENTS, "assoc-001", datetime.date(2025, 2, 1))
    assert first.bank == {
        "operating": BankExpected(None, None, None, 107_975, 0, []),
        "reserve": BankExpected(None, None, None, 48_040, 0, []),
    }
    # On the day of the transfer, before the fee: the transfer is in the
    # books, and the check of the 15th has cleared.
    on_the_25th = expected(
        BANK_WORLD, BANK_EVENTS, "assoc-001", datetime.date(2025, 1, 25)
    )
    assert (
        on_the_25th.balances["operating_cash"],
        on_the_25th.balances["reserve_cash"],
        on_the_25th.balances["due_to_reserve"],
        on_the_25th.balances["expense_bank_fees"],
        on_the_25th.transfers,
        on_the_25th.bank["operating"].outstanding_payments,
    ) == (102_000, 55_000, 0, 0, [("2025-01-25", 5_000, PAID_BY)], [])
    # The day before the transfer the operating fund owes the reserve fund
    # its 5,000, and check 1001, issued on the 15th, was outstanding until
    # the 20th.
    before = expected(BANK_WORLD, BANK_EVENTS, "assoc-001", datetime.date(2025, 1, 24))
    assert (before.balances["due_to_reserve"], before.transfers) == (-5_000, [])
    on_the_19th = expected(
        BANK_WORLD, BANK_EVENTS, "assoc-001", datetime.date(2025, 1, 19)
    )
    assert on_the_19th.bank["operating"].outstanding_payments == [
        ("check", "1001", 3_000)
    ]
    assert on_the_19th.bank["operating"].deposits_in_transit_cents == 0


def test_the_oracle_counts_only_events_dated_by_the_day_it_is_given() -> None:
    """A day earlier, the February assessment is not counted; a month later,
    the February payment and invoice are; and a day before any event the
    books hold the opening cash and nothing else."""
    january = expected(WORLD, EVENTS, "assoc-001", datetime.date(2025, 1, 31))
    assert len(january.charges) == 2
    assert january.unit_balances == {"unit-001-0001": -12_000, "unit-001-0002": 6_000}
    assert (
        january.balances["assessments_receivable"],
        january.balances["prepaid_assessments"],
        january.balances["due_to_reserve"],
        january.balances["operating_assessment_revenue"],
    ) == (6_000, -12_000, -5_000, -15_000)

    february = expected(WORLD, EVENTS, "assoc-001", datetime.date(2025, 2, 28))
    assert february.unit_balances == {"unit-001-0001": -2_000, "unit-001-0002": 0}
    assert (
        february.balances["operating_cash"],
        february.balances["assessments_receivable"],
        february.balances["operating_payable"],
        february.balances["expense_plumbing"],
    ) == (82_000, 0, -4_000, 4_000)
    assert february.vendor_payables == {"vendor-001": 4_000, "vendor-002": 7_000}
    assert len(february.payments) == 4 and len(february.bills) == 3

    before = expected(WORLD, EVENTS, "assoc-001", datetime.date(2024, 12, 31))
    assert (before.charges, before.payments, before.bills) == ([], [], [])
    assert before.unit_balances == {"unit-001-0001": 0, "unit-001-0002": 0}
    assert before.vendor_payables == {}
    assert {role: cents for role, cents in before.balances.items() if cents} == {
        "operating_cash": 50_000,
        "reserve_cash": 90_000,
        "operating_fund_balance": -50_000,
        "reserve_fund_balance": -90_000,
    }


def test_the_oracle_keeps_associations_apart() -> None:
    """The other association's events give the other association's books,
    and an association that is not in the world is an error."""
    other = expected(WORLD, EVENTS, "assoc-002", datetime.date(2025, 2, 28))
    assert other.charges == [("unit-002-0001", "2025-01", "2025-01-01", 10_000, 2_500)]
    assert other.payments == [("unit-002-0001", "2025-01-01", 10_000, "ach")]
    assert other.bills == [] and other.vendor_payables == {}
    assert other.unit_balances == {"unit-002-0001": 0}
    assert (other.balances["operating_cash"], other.balances["reserve_cash"]) == (
        10_007,
        9,
    )
    with pytest.raises(StopIteration):
        expected(WORLD, EVENTS, "assoc-003", datetime.date(2025, 2, 28))


def test_the_oracle_reads_the_event_file_in_order(tmp_path: Path) -> None:
    """`read_events` gives every event of events.jsonl, in file order."""
    path = tmp_path / EVENTS_FILE
    path.write_text("".join(dump_line(event) for event in EVENTS), encoding="ascii")
    assert list(read_events(path)) == EVENTS


def test_the_oracle_balances_in_each_fund_at_small_scale(small_world: Written) -> None:
    """For every association of the small world, at the end of each of the
    first three months, the oracle's balances sum to zero inside each fund,
    and what the units owe and have in credit are its receivable and prepaid
    figures."""
    reserve_roles = {
        "reserve_cash",
        "due_from_operating",
        "reserve_payable",
        "reserve_fund_balance",
        "reserve_assessment_revenue",
        "reserve_interest_income",
        "expense_roofing",
        "expense_painting",
        "expense_paving",
    }
    for association in small_world.world["associations"]:
        for last_day in ((1, 31), (2, 28), (3, 31)):
            found = expected(
                small_world.world,
                small_world.events,
                association["key"],
                datetime.date(2025, *last_day),
            )
            assert len(found.balances) == 26
            reserve = sum(found.balances[role] for role in reserve_roles)
            assert reserve == 0, (association["key"], last_day)
            assert sum(found.balances.values()) == 0, (association["key"], last_day)
            owed = [b for b in found.unit_balances.values() if b > 0]
            credit = [b for b in found.unit_balances.values() if b < 0]
            assert found.balances["assessments_receivable"] == sum(owed)
            assert found.balances["prepaid_assessments"] == sum(credit)
            assert found.charges and found.payments and found.bills


def test_the_oracle_shares_nothing_with_the_code_it_checks() -> None:
    """`world/oracle.py` imports nothing from `ledger`, `actions` or
    `django.db`, and nothing from `world.replay`: it imports only from the
    standard library."""
    source = (SERVER_ROOT / "world" / "oracle.py").read_text()
    imported: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "a relative import"
            assert node.module is not None
            imported.add(node.module)
    assert imported == {
        "json",
        "collections.abc",
        "dataclasses",
        "datetime",
        "pathlib",
        "typing",
    }
    for banned in ("ledger", "actions", "django", "world"):
        assert not any(
            name == banned or name.startswith(f"{banned}.") for name in imported
        ), banned
    # Nothing is loaded by name at run time either.
    for word in ("import_module", "__import__", "importlib"):
        assert word not in source
    assert oracle.__file__ == str(SERVER_ROOT / "world" / "oracle.py")
