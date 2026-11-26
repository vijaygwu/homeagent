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
