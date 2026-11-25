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
from world.oracle import Expected, expected, read_events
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
    written out here."""
    found = expected(WORLD, EVENTS, "assoc-001", datetime.date(2025, 2, 1))

    assert found == Expected(
        balances={
            # 50,000 opening and payments of 10,000, 12,000 and 4,000.
            "operating_cash": 76_000,
            "reserve_cash": 90_000,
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
        unit_balances={"unit-001-0001": -2_000, "unit-001-0002": 6_000},
        vendor_payables={"vendor-001": 3_000, "vendor-002": 7_000},
    )
    assert len(found.balances) == 24
    assert sum(found.balances.values()) == 0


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
            assert len(found.balances) == 24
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
