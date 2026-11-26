"""The chart data, the payload types, and the checks post_entry makes before
it touches the database. No test here needs the database."""

import datetime
import itertools
from typing import Any
from uuid import UUID

import pytest
from pydantic import BaseModel, ValidationError

from actions.registry import CommandError
from ledger.chart import ACCOUNTS, FUNDS, INTERFUND_ROLES
from ledger.commands.post_journal_entry import PostJournalEntryPayload
from ledger.commands.set_up_ledger import SetUpLedgerPayload, month_spans
from ledger.models import ACCOUNT_TYPES, FUND_CODES, SUBLEDGERS, Account
from ledger.posting import Line, check_lines, signed_cents
from tenancy.models import VENDOR_TRADES

ID = "01960000-0000-7000-8000-0000000000a1"
OPERATING = UUID("01960000-0000-7000-8000-0000000000f1")
RESERVE = UUID("01960000-0000-7000-8000-0000000000f2")


def errors_of(model: type[BaseModel], payload: dict[str, Any]) -> list[str]:
    """`field: type` for each error the payload raises; [] if it is valid."""
    try:
        model.model_validate(payload)
    except ValidationError as exc:
        return [
            f"{'.'.join(str(part) for part in error['loc'])}: {error['type']}"
            for error in exc.errors()
        ]
    return []


def account(role: str, fund_id: UUID = OPERATING) -> Account:
    """An unsaved account: check_lines reads only its fund and its role."""
    return Account(role=role, fund_id=fund_id, subledger="none")


# --- The chart ---------------------------------------------------------------


def test_chart_has_two_funds_and_26_accounts_with_unique_codes_and_roles() -> None:
    """The chart is 2 funds and 26 accounts; no code and no role repeats, and
    every value is one the database's checks accept."""
    assert [fund.code for fund in FUNDS] == FUND_CODES
    assert len(ACCOUNTS) == 26
    assert len({row.code for row in ACCOUNTS}) == 26
    assert len({row.role for row in ACCOUNTS}) == 26
    assert len({row.name for row in ACCOUNTS}) == 26
    for row in ACCOUNTS:
        assert row.fund in FUND_CODES, row
        assert len(row.code) == 4 and row.code.isdecimal(), row
        assert row.type in ACCOUNT_TYPES, row
        assert row.subledger in SUBLEDGERS, row
    assert [row.fund for row in ACCOUNTS].count("operating") == 17
    assert [row.fund for row in ACCOUNTS].count("reserve") == 9


def test_every_expense_role_names_a_vendor_trade() -> None:
    """The expense accounts are one per vendor trade and, since M1 child 7,
    bank fees, and no other: roofing, painting and paving in the reserve
    fund, the other nine trades and bank fees in operating."""
    expenses = {row.role: row for row in ACCOUNTS if row.type == "expense"}
    assert set(expenses) == {f"expense_{trade}" for trade in VENDOR_TRADES} | {
        "expense_bank_fees"
    }
    assert len(expenses) == 13
    assert {role for role, row in expenses.items() if row.fund == "reserve"} == {
        "expense_roofing",
        "expense_painting",
        "expense_paving",
    }
    assert all(row.subledger == "none" for row in expenses.values())


def test_subledger_accounts_and_interfund_accounts_are_the_ones_named() -> None:
    """Receivable and prepaid lines carry a unit, the two payable accounts a
    vendor, and the interfund pair is one account in each fund."""
    by_kind: dict[str, set[str]] = {"owner": set(), "vendor": set()}
    for row in ACCOUNTS:
        if row.subledger != "none":
            by_kind[row.subledger].add(row.role)
    assert by_kind == {
        "owner": {"assessments_receivable", "prepaid_assessments"},
        "vendor": {"operating_payable", "reserve_payable"},
    }
    assert {
        (row.role, row.fund) for row in ACCOUNTS if row.role in INTERFUND_ROLES
    } == {
        ("due_to_reserve", "operating"),
        ("due_from_operating", "reserve"),
    }


# --- Lines and the check before posting --------------------------------------


def test_line_amounts_are_signed_and_a_side_becomes_a_sign() -> None:
    """A debit is stored positive and a credit negative; a line carries no
    unit and no vendor unless it is given one."""
    assert signed_cents("debit", 1_250) == 1_250
    assert signed_cents("credit", 1_250) == -1_250
    line = Line(account("operating_cash"), signed_cents("credit", 99))
    assert (line.amount_cents, line.unit_id, line.vendor_id) == (-99, None, None)
    unit_id = UUID(ID)
    owner_line = Line(account("assessments_receivable"), 5, unit_id=unit_id)
    assert (owner_line.unit_id, owner_line.vendor_id) == (unit_id, None)


def refused(lines: list[Line]) -> str | None:
    """The code check_lines refuses the lines with, or None."""
    try:
        check_lines(lines)
    except CommandError as exc:
        return exc.code
    return None


def test_check_lines_requires_two_lines_and_a_balance_inside_every_fund() -> None:
    """Fewer than two lines, a total that is off by a cent, and a total that
    is zero only across funds are all `unbalanced`."""
    cash, expense = account("operating_cash"), account("expense_pool")
    reserve_cash = account("reserve_cash", RESERVE)
    reserve_balance = account("reserve_fund_balance", RESERVE)

    assert refused([Line(expense, 100), Line(cash, -100)]) is None
    assert (
        refused(
            [
                Line(expense, 100),
                Line(cash, -100),
                Line(reserve_cash, 7),
                Line(reserve_balance, -7),
            ]
        )
        is None
    )
    # Three lines that balance are as good as two.
    assert refused([Line(expense, 60), Line(expense, 40), Line(cash, -100)]) is None

    assert refused([]) == "unbalanced"
    assert refused([Line(expense, 100)]) == "unbalanced"
    # One line is too few whatever it sums to: the count is a rule of its own.
    assert refused([Line(expense, 0)]) == "unbalanced"
    assert refused([Line(expense, 100), Line(cash, -99)]) == "unbalanced"
    # Zero in total, and out of balance by 100 in each fund.
    assert refused([Line(cash, 100), Line(reserve_balance, -100)]) == "unbalanced"
    assert (
        refused(
            [
                Line(expense, 100),
                Line(cash, -100),
                Line(reserve_cash, 7),
                Line(reserve_balance, -8),
            ]
        )
        == "unbalanced"
    )


def test_check_lines_requires_the_interfund_accounts_to_move_together() -> None:
    """What the operating fund owes is what the reserve fund is owed: an
    entry that moves one of the two accounts without the other is
    `unbalanced`, even though it balances inside each fund."""
    due_to = account("due_to_reserve")
    revenue = account("operating_assessment_revenue")
    due_from = account("due_from_operating", RESERVE)
    reserve_balance = account("reserve_fund_balance", RESERVE)
    reserve_revenue = account("reserve_assessment_revenue", RESERVE)

    one_sided = [Line(due_from, 500), Line(reserve_balance, -500)]
    assert refused(one_sided) == "unbalanced"
    assert refused([Line(revenue, 500), Line(due_to, -500)]) == "unbalanced"
    # Both move, by different amounts.
    assert (
        refused(
            [
                Line(revenue, 500),
                Line(due_to, -500),
                Line(due_from, 400),
                Line(reserve_revenue, -400),
            ]
        )
        == "unbalanced"
    )
    # The reserve share of an assessment: the operating fund owes it, the
    # reserve fund is owed it.
    assert (
        refused(
            [
                Line(revenue, 500),
                Line(due_to, -500),
                Line(due_from, 500),
                Line(reserve_revenue, -500),
            ]
        )
        is None
    )


# --- Payload types -----------------------------------------------------------


def _set_up(first_period: Any, **amounts: Any) -> dict[str, Any]:
    return {
        "association_id": ID,
        "first_period": first_period,
        "opening_operating_cash_cents": 0,
        "opening_reserve_cash_cents": 0,
        **amounts,
    }


@pytest.mark.parametrize(
    ("first_period", "expected"),
    [
        ("2000-01", []),
        ("2025-12", []),
        ("2099-01", []),
        (" 2025-01 ", []),
        ("2099-02", ["first_period: first_period_too_late"]),
        ("2099-12", ["first_period: first_period_too_late"]),
        ("1999-12", ["first_period: string_pattern_mismatch"]),
        ("2100-01", ["first_period: string_pattern_mismatch"]),
        ("0000-01", ["first_period: string_pattern_mismatch"]),
        ("2025-13", ["first_period: string_pattern_mismatch"]),
        ("2025-00", ["first_period: string_pattern_mismatch"]),
        ("2025-1", ["first_period: string_pattern_mismatch"]),
        ("2025-01-01", ["first_period: string_pattern_mismatch"]),
        ("2025/01", ["first_period: string_pattern_mismatch"]),
        (202501, ["first_period: string_type"]),
        (None, ["first_period: string_type"]),
    ],
)
def test_month_is_yyyy_mm_from_2000_to_2099(
    first_period: Any, expected: list[str]
) -> None:
    """A Month is YYYY-MM with a year from 2000 to 2099 and a month from 01
    to 12, and a ledger starts no later than 2099-01."""
    assert errors_of(SetUpLedgerPayload, _set_up(first_period)) == expected


def test_opening_amounts_are_integer_cents_and_may_be_zero() -> None:
    """Opening cash is strict integer cents from 0 to 10^12."""
    assert errors_of(SetUpLedgerPayload, _set_up("2025-01")) == []
    top = _set_up("2025-01", opening_operating_cash_cents=10**12)
    assert errors_of(SetUpLedgerPayload, top) == []
    for bad, kind in ((-1, "greater_than_equal"), (10**12 + 1, "less_than_equal")):
        payload = _set_up("2025-01", opening_reserve_cash_cents=bad)
        assert errors_of(SetUpLedgerPayload, payload) == [
            f"opening_reserve_cash_cents: {kind}"
        ]
    for bad_type in ("100", 100.0, True):
        payload = _set_up("2025-01", opening_operating_cash_cents=bad_type)
        assert errors_of(SetUpLedgerPayload, payload) == [
            "opening_operating_cash_cents: int_type"
        ]


def _entry(lines: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "association_id": ID,
        "entry_date": "2025-01-15",
        "memo": "Unit test",
        "lines": lines,
    }


def _line(**changes: Any) -> dict[str, Any]:
    return {"account_id": ID, "side": "debit", "amount_cents": 100, **changes}


def test_a_payload_line_is_a_side_and_a_positive_amount() -> None:
    """A line's amount is a strict integer from 1 to 10^12, its side is
    debit or credit, and it takes no other field: no sign, no fund."""
    assert errors_of(PostJournalEntryPayload, _entry([_line(), _line()])) == []
    cases: list[tuple[dict[str, Any], str]] = [
        ({"amount_cents": 0}, "lines.0.amount_cents: greater_than_equal"),
        ({"amount_cents": -100}, "lines.0.amount_cents: greater_than_equal"),
        ({"amount_cents": 10**12 + 1}, "lines.0.amount_cents: less_than_equal"),
        ({"amount_cents": "100"}, "lines.0.amount_cents: int_type"),
        ({"amount_cents": 1.0}, "lines.0.amount_cents: int_type"),
        ({"side": "left"}, "lines.0.side: literal_error"),
        ({"fund_id": ID}, "lines.0.fund_id: extra_forbidden"),
        ({"account_id": "1000"}, "lines.0.account_id: uuid_parsing"),
    ]
    for changes, expected in cases:
        payload = _entry([_line(**changes), _line()])
        assert errors_of(PostJournalEntryPayload, payload) == [expected], changes
    top = _entry([_line(amount_cents=10**12), _line(amount_cents=1)])
    assert errors_of(PostJournalEntryPayload, top) == []


@pytest.mark.parametrize(
    ("count", "expected"),
    [
        (0, ["lines: too_short"]),
        (1, ["lines: too_short"]),
        (2, []),
        (100, []),
        (101, ["lines: too_long"]),
    ],
)
def test_an_entry_payload_has_2_to_100_lines(count: int, expected: list[str]) -> None:
    """Fewer than 2 lines or more than 100 is a validation error."""
    payload = _entry([_line() for _ in range(count)])
    assert errors_of(PostJournalEntryPayload, payload) == expected


def test_month_spans_are_whole_calendar_months_in_order() -> None:
    """Twelve consecutive months from the first, each from its first day to
    its last, across a year end and through a leap February."""
    spans = month_spans("2023-11", 12)
    assert len(spans) == 12
    assert spans[0] == (datetime.date(2023, 11, 1), datetime.date(2023, 11, 30))
    assert spans[1] == (datetime.date(2023, 12, 1), datetime.date(2023, 12, 31))
    assert spans[2] == (datetime.date(2024, 1, 1), datetime.date(2024, 1, 31))
    assert spans[3] == (datetime.date(2024, 2, 1), datetime.date(2024, 2, 29))
    assert spans[11] == (datetime.date(2024, 10, 1), datetime.date(2024, 10, 31))
    for (_, last_day), (next_first, _) in itertools.pairwise(spans):
        assert next_first == last_day + datetime.timedelta(days=1)
    assert month_spans("2099-01", 12)[-1] == (
        datetime.date(2099, 12, 1),
        datetime.date(2099, 12, 31),
    )
