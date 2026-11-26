"""The second oracle: what the four statements should show, from the files
alone. Every expected figure here is written out by hand: a hand-written
world of two units, two vendors and three months, and the tables under
"What the founder should see" in docs/specs/m1-8-budgets-statements.md
for the full world (L8-19, L8-21)."""

import ast
from pathlib import Path
from typing import Any

import pytest

from world import oracle_statements
from world.oracle_statements import (
    FUNDS,
    INCOME_ROLES,
    POSITION_ROLES,
    REVENUE_ROLES,
    Aged,
    ExpectedStatements,
    IncomeFigures,
    Position,
    UnitAged,
    age_column,
    budget,
    expected_statements,
)
from world.tests.conftest import Written
from world.tests.test_oracle import _assessment, _invoice, _payment

SERVER_ROOT = Path(__file__).resolve().parents[2]

# A hand-written world: one association of two units, billed 10,000 a
# month, 2,500 of it for the reserve fund, and a second association whose
# events must be passed over.
WORLD: dict[str, Any] = {
    "associations": [
        {
            "key": "assoc-001",
            "assessment_cents_2025": 10_000,
            "reserve_cents_2025": 2_500,
            "operating_spend_percent": 80,
            "opening_operating_cash_cents": 100_000,
            "opening_reserve_cash_cents": 50_000,
            "operating_bank_fee_cents": 25,
            "reserve_interest_bps": 96,
        },
        {
            "key": "assoc-002",
            "assessment_cents_2025": 99_999,
            "reserve_cents_2025": 9_999,
            "operating_spend_percent": 50,
            "opening_operating_cash_cents": 7,
            "opening_reserve_cash_cents": 9,
            "operating_bank_fee_cents": 1,
            "reserve_interest_bps": 1,
        },
    ],
    "units": [
        {"key": "unit-001-0001", "association": "assoc-001"},
        {"key": "unit-001-0002", "association": "assoc-001"},
        {"key": "unit-002-0001", "association": "assoc-002"},
    ],
}


def _paid(
    seq: int, day: str, vendor: str, number: str, account: str, cents: int
) -> dict[str, Any]:
    """A vendor's bill paid by check from the account of that name."""
    return {
        "type": "vendor_payment_issued",
        "seq": seq,
        "date": day,
        "association": "assoc-001",
        "vendor": vendor,
        "invoice_number": number,
        "amount_cents": cents,
        "method": "check",
        "check_number": 1000 + seq,
        "reference": None,
        "account": account,
        "paid_by": "staff-accountant-1",
    }


def _bank(seq: int, day: str, account: str, kind: str, cents: int) -> dict[str, Any]:
    """A fee the bank took or interest it paid."""
    return {
        "type": "bank_transaction",
        "seq": seq,
        "date": day,
        "association": "assoc-001",
        "account": account,
        "kind": kind,
        "direction": "out" if kind == "fee" else "in",
        "amount_cents": cents,
        "reference": f"{kind}-{day}",
        "description": kind,
    }


# Three months of assoc-001, in file order: by date. Every month both units
# are billed, the bank takes a fee of 25 and pays interest.
EVENTS: list[dict[str, Any]] = [
    _assessment(1, "2025-01-01", "unit-001-0001", "2025-01"),
    _assessment(2, "2025-01-01", "unit-001-0002", "2025-01"),
    _assessment(3, "2025-01-01", "unit-002-0001", "2025-01"),
    _invoice(1, "2025-01-05", "vendor-001", "INV-A", "plumbing", "operating", 3_000),
    _invoice(2, "2025-01-08", "vendor-002", "INV-B", "roofing", "reserve", 7_000),
    _payment(1, "2025-01-10", "unit-001-0001", 10_000, "check"),
    _paid(1, "2025-01-20", "vendor-001", "INV-A", "operating", 3_000),
    {
        "type": "reserve_transfer",
        "seq": 1,
        "date": "2025-01-25",
        "association": "assoc-001",
        "amount_cents": 5_000,
        "made_by": "staff-accountant-1",
    },
    _bank(1, "2025-01-31", "operating", "fee", 25),
    _bank(2, "2025-01-31", "reserve", "interest", 40),
    _assessment(4, "2025-02-01", "unit-001-0001", "2025-02"),
    _assessment(5, "2025-02-01", "unit-001-0002", "2025-02"),
    _payment(2, "2025-02-03", "unit-001-0002", 6_000, "ach"),
    _invoice(3, "2025-02-10", "vendor-001", "INV-C", "landscaping", "operating", 2_000),
    _payment(3, "2025-02-15", "unit-001-0001", 25_000, "ach"),
    _paid(2, "2025-02-20", "vendor-002", "INV-B", "reserve", 7_000),
    _bank(3, "2025-02-28", "operating", "fee", 25),
    _bank(4, "2025-02-28", "reserve", "interest", 41),
    _assessment(6, "2025-03-01", "unit-001-0001", "2025-03"),
    _assessment(7, "2025-03-01", "unit-001-0002", "2025-03"),
    _invoice(4, "2025-03-10", "vendor-002", "INV-D", "paving", "reserve", 900),
    _bank(5, "2025-03-31", "operating", "fee", 25),
    _bank(6, "2025-03-31", "reserve", "interest", 42),
]
# The budget of the hand-written association, each month: 2 x 7,500 and
# 2 x 2,500 of assessments; a month of 0.96 percent a year on 50,000, which
# is 40; the fee of 25; a ninth of 80 percent of 15,000, which is 1,333;
# and a sixth of 5,000, which is 833.
OPERATING_TRADE, RESERVE_TRADE = 1_333, 833
NINE = (
    "landscaping",
    "pool",
    "janitorial",
    "pest_control",
    "plumbing",
    "electrical",
    "hvac",
    "general_handyman",
    "tree_service",
)
THREE = ("roofing", "painting", "paving")


def _income(months: int, **actual: tuple[int, int]) -> dict[str, IncomeFigures]:
    """The sixteen roles of the hand-written association after `months`
    months of 2025. `actual` gives a role's month and year so far; a role
    it does not name has none. The budget is the same every month."""
    monthly = {
        "operating_assessment_revenue": 15_000,
        "reserve_assessment_revenue": 5_000,
        "reserve_interest_income": 40,
        "expense_bank_fees": 25,
        **{f"expense_{trade}": OPERATING_TRADE for trade in NINE},
        **{f"expense_{trade}": RESERVE_TRADE for trade in THREE},
    }
    return {
        role: IncomeFigures(
            month_actual_cents=actual.get(role, (0, 0))[0],
            month_budget_cents=cents,
            ytd_actual_cents=actual.get(role, (0, 0))[1],
            ytd_budget_cents=cents * months,
            annual_budget_cents=cents * 12,
        )
        for role, cents in monthly.items()
    }


def test_the_second_oracle_on_a_hand_written_world() -> None:
    """Three months of one association, every leaf written out by hand:
    the five figures of each revenue and expense role against the budget,
    each balance on its natural side with each fund's two results, what
    each unit owes by age and has paid ahead, and what each vendor is owed
    by fund and by age."""
    assert budget(WORLD, "assoc-001", 2025) == {
        role: figures.month_budget_cents for role, figures in _income(1).items()
    }

    # January.
    assert expected_statements(
        WORLD, EVENTS, "assoc-001", "2025-01"
    ) == ExpectedStatements(
        income=_income(
            1,
            operating_assessment_revenue=(15_000, 15_000),
            reserve_assessment_revenue=(5_000, 5_000),
            reserve_interest_income=(40, 40),
            expense_bank_fees=(25, 25),
            expense_plumbing=(3_000, 3_000),
            expense_roofing=(7_000, 7_000),
        ),
        position=Position(
            balances={
                # 100,000 and a receipt of 10,000, less a check of 3,000, a
                # transfer of 5,000 and a fee of 25.
                "operating_cash": 101_975,
                # The second unit has not paid.
                "assessments_receivable": 10_000,
                "operating_payable": 0,
                "prepaid_assessments": 0,
                # 5,000 was billed for the reserve fund and 5,000 moved.
                "due_to_reserve": 0,
                "operating_fund_balance": 100_000,
                # 50,000, the transfer and interest of 40. The roof is not
                # paid yet.
                "reserve_cash": 55_040,
                "due_from_operating": 0,
                "reserve_payable": 7_000,
                "reserve_fund_balance": 50_000,
            },
            prior_years_net={"operating": 0, "reserve": 0},
            # 15,000 less 3,000 and 25; and 5,040 less 7,000, a loss.
            net_income_ytd={"operating": 11_975, "reserve": -1_960},
        ),
        # A charge due on the 1st is 30 days old on the 31st.
        receivables={"unit-001-0002": UnitAged(Aged(10_000, 0, 0, 0), 0)},
        payables={
            "operating": {},
            # Invoiced on the 8th: 23 days old.
            "reserve": {"vendor-002": Aged(7_000, 0, 0, 0)},
        },
    )

    # February. The first unit has paid 35,000 against 20,000 billed. The
    # second paid 6,000, which goes to its oldest charge: January keeps
    # 4,000 open at 58 days, and February's 10,000 is 27 days old.
    february = expected_statements(WORLD, EVENTS, "assoc-001", "2025-02")
    assert february.receivables == {
        "unit-001-0001": UnitAged(Aged(0, 0, 0, 0), 15_000),
        "unit-001-0002": UnitAged(Aged(10_000, 4_000, 0, 0), 0),
    }
    # The roof was paid on the 20th; the landscaping of the 10th is owed.
    assert february.payables == {
        "operating": {"vendor-001": Aged(2_000, 0, 0, 0)},
        "reserve": {},
    }
    assert february.income["expense_landscaping"] == IncomeFigures(
        2_000, OPERATING_TRADE, 2_000, 2 * OPERATING_TRADE, 12 * OPERATING_TRADE
    )
    assert february.income["expense_plumbing"] == IncomeFigures(
        0, OPERATING_TRADE, 3_000, 2 * OPERATING_TRADE, 12 * OPERATING_TRADE
    )
    assert february.income["reserve_interest_income"] == IncomeFigures(
        41, 40, 81, 80, 480
    )
    assert february.position.net_income_ytd == {"operating": 24_950, "reserve": 3_081}

    # March.
    assert expected_statements(
        WORLD, EVENTS, "assoc-001", "2025-03"
    ) == ExpectedStatements(
        income=_income(
            3,
            operating_assessment_revenue=(15_000, 45_000),
            reserve_assessment_revenue=(5_000, 15_000),
            reserve_interest_income=(42, 123),
            expense_bank_fees=(25, 75),
            expense_plumbing=(0, 3_000),
            expense_landscaping=(0, 2_000),
            expense_roofing=(0, 7_000),
            expense_paving=(900, 900),
        ),
        position=Position(
            balances={
                # 100,000 and receipts of 41,000, less 3,000 paid, 5,000
                # moved and three fees of 25.
                "operating_cash": 132_925,
                # The second unit was billed 30,000 and paid 6,000.
                "assessments_receivable": 24_000,
                # Invoices of 5,000 less the 3,000 paid.
                "operating_payable": 2_000,
                # The first unit was billed 30,000 and paid 35,000.
                "prepaid_assessments": 5_000,
                # 15,000 billed for the reserve fund and 5,000 moved.
                "due_to_reserve": 10_000,
                "operating_fund_balance": 100_000,
                # 50,000 and 5,000 moved and interest of 123, less 7,000.
                "reserve_cash": 48_123,
                "due_from_operating": 10_000,
                "reserve_payable": 900,
                "reserve_fund_balance": 50_000,
            },
            prior_years_net={"operating": 0, "reserve": 0},
            # 45,000 less 5,000 of invoices and 75 of fees; 15,123 less
            # 7,900 of invoices.
            net_income_ytd={"operating": 39_925, "reserve": 7_223},
        ),
        receivables={
            "unit-001-0001": UnitAged(Aged(0, 0, 0, 0), 5_000),
            # March's 10,000 at 30 days, February's at 58, and what is left
            # of January's at 89.
            "unit-001-0002": UnitAged(Aged(10_000, 10_000, 4_000, 0), 0),
        },
        payables={
            # Invoiced February 10: 49 days old.
            "operating": {"vendor-001": Aged(0, 2_000, 0, 0)},
            # Invoiced March 10: 21 days old.
            "reserve": {"vendor-002": Aged(900, 0, 0, 0)},
        },
    )

    # The leaves tie, fund by fund, though the oracle returns no total:
    # assets are liabilities and the fund balance with the year's result.
    for period in ("2025-01", "2025-02", "2025-03"):
        want = expected_statements(WORLD, EVENTS, "assoc-001", period)
        for fund in FUNDS:
            signed = sum(
                (1 if sign == 1 else -1) * want.position.balances[role]
                for role, (of_fund, sign) in POSITION_ROLES.items()
                if of_fund == fund
            )
            assert signed == (
                want.position.prior_years_net[fund] + want.position.net_income_ytd[fund]
            ), (period, fund)


def test_the_second_oracle_keeps_associations_and_years_apart() -> None:
    """An event of another association is passed over, an event dated after
    the month is not counted, and what was earned and spent in an earlier
    year is each fund's result of earlier years and not in the year so
    far."""
    other = expected_statements(WORLD, EVENTS, "assoc-002", "2025-01")
    assert other.income["operating_assessment_revenue"].month_actual_cents == 7_500
    assert other.income["expense_plumbing"].ytd_actual_cents == 0
    assert other.receivables == {"unit-002-0001": UnitAged(Aged(10_000, 0, 0, 0), 0)}
    assert other.payables == {"operating": {}, "reserve": {}}
    assert other.position.balances["operating_cash"] == 7

    # The same events, read for January 2026: nothing happened that month,
    # and all of 2025 is behind the year. The world of this test holds no
    # figures for 2026, so the budget of 2025 is given under that name.
    world_2026 = {
        **WORLD,
        "associations": [
            {
                **association,
                "assessment_cents_2026": association["assessment_cents_2025"],
                "reserve_cents_2026": association["reserve_cents_2025"],
            }
            for association in WORLD["associations"]
        ],
    }
    later = expected_statements(world_2026, EVENTS, "assoc-001", "2026-01")
    assert all(
        figures.month_actual_cents == figures.ytd_actual_cents == 0
        for figures in later.income.values()
    )
    assert later.position.prior_years_net == {"operating": 39_925, "reserve": 7_223}
    assert later.position.net_income_ytd == {"operating": 0, "reserve": 0}
    # Everything the second unit owes is over 90 days old by then.
    assert later.receivables["unit-001-0002"] == UnitAged(Aged(0, 0, 0, 24_000), 0)
    with pytest.raises(KeyError, match="assessment_cents_2026"):
        expected_statements(WORLD, EVENTS, "assoc-001", "2026-01")


@pytest.mark.parametrize(
    ("days", "column"),
    [(0, 0), (30, 0), (31, 1), (60, 1), (61, 2), (90, 2), (91, 3), (400, 3)],
)
def test_the_second_oracle_puts_an_age_in_its_column(days: int, column: int) -> None:
    """Ages of 30, 31, 60, 61, 90 and 91 days fall in the first, second,
    second, third, third and fourth column."""
    assert age_column(days) == column


def _sum(figures: list[IncomeFigures]) -> tuple[int, int, int, int]:
    """Month actual, month budget, year to date actual and year to date
    budget of some roles together."""
    return (
        sum(row.month_actual_cents for row in figures),
        sum(row.month_budget_cents for row in figures),
        sum(row.ytd_actual_cents for row in figures),
        sum(row.ytd_budget_cents for row in figures),
    )


def _fund_rows(
    want: ExpectedStatements, fund: str
) -> dict[str, tuple[int, int, int, int]]:
    """A fund's Revenue, Expenses and Net income rows of the spec's income
    statement table, summed here from the oracle's leaves."""
    revenue = _sum(
        [
            want.income[role]
            for role, of_fund in INCOME_ROLES.items()
            if of_fund == fund and role in REVENUE_ROLES
        ]
    )
    expenses = _sum(
        [
            want.income[role]
            for role, of_fund in INCOME_ROLES.items()
            if of_fund == fund and role not in REVENUE_ROLES
        ]
    )
    net = (
        revenue[0] - expenses[0],
        revenue[1] - expenses[1],
        revenue[2] - expenses[2],
        revenue[3] - expenses[3],
    )
    return {"Revenue": revenue, "Expenses": expenses, "Net income": net}


def _balance_sheet_row(want: ExpectedStatements, fund: str) -> tuple[int, ...]:
    """A fund's row of the spec's balance sheet table, summed here from the
    oracle's leaves: total assets, total liabilities, the fund balance
    accounts, net income for the year so far, and the fund balance at the
    end of the month."""
    of_fund = {
        role: want.position.balances[role]
        for role, (code, _) in POSITION_ROLES.items()
        if code == fund
    }
    assets = sum(
        cents for role, cents in of_fund.items() if POSITION_ROLES[role][1] == 1
    )
    equity = sum(
        cents for role, cents in of_fund.items() if role.endswith("fund_balance")
    )
    liabilities = sum(of_fund.values()) - assets - equity
    this_year = want.position.net_income_ytd[fund]
    end = equity + want.position.prior_years_net[fund] + this_year
    # Every fund is in balance.
    assert assets == liabilities + end, fund
    return assets, liabilities, equity, this_year, end


def _age_row(want: ExpectedStatements) -> tuple[int, ...]:
    """A month's row of the spec's age table, summed here from the oracle's
    leaves: units owing, what they owe at 0 to 30 days and older, units in
    credit and their credit, and for each fund the vendors owed and what
    they are owed at 0 to 30 days."""
    owing = [row for row in want.receivables.values() if row.owed != Aged(0, 0, 0, 0)]
    credit = [
        row.prepaid_cents for row in want.receivables.values() if row.prepaid_cents
    ]
    vendors = []
    for fund in FUNDS:
        rows = want.payables[fund].values()
        # Nothing in these two months is older than 30 days.
        assert all(
            (row.days_31_60_cents, row.days_61_90_cents, row.days_over_90_cents)
            == (0, 0, 0)
            for row in rows
        )
        vendors += [len(rows), sum(row.days_0_30_cents for row in rows)]
    return (
        len(owing),
        sum(row.owed.days_0_30_cents for row in owing),
        sum(
            row.owed.days_31_60_cents
            + row.owed.days_61_90_cents
            + row.owed.days_over_90_cents
            for row in owing
        ),
        len(credit),
        sum(credit),
        *vendors,
    )


def test_the_second_oracle_gives_the_tables_of_the_spec(full_world: Written) -> None:
    """For seed 1 at full scale, with no database, the second oracle gives
    every figure of the three tables under "What the founder should see"
    in docs/specs/m1-8-budgets-statements.md for `assoc-001`, and the
    budget figures above them. Where a table shows a total, the oracle's
    leaves are summed here."""
    world = full_world.world
    events = [
        event for event in full_world.events if event["association"] == "assoc-001"
    ]
    january = expected_statements(world, events, "assoc-001", "2025-01")
    february = expected_statements(world, events, "assoc-001", "2025-02")

    # The budget for 2025, each month.
    monthly = budget(world, "assoc-001", 2025)
    assert monthly == {
        "operating_assessment_revenue": 7_078_800,
        **{f"expense_{trade}": 684_284 for trade in NINE},
        "expense_bank_fees": 2_500,
        "reserve_assessment_revenue": 2_359_600,
        "reserve_interest_income": 251_376,
        **{f"expense_{trade}": 393_266 for trade in THREE},
    }
    # For the year: operating revenue and expenses, reserve revenue and
    # expenses.
    annual = {
        role: figures.annual_budget_cents for role, figures in january.income.items()
    }
    assert annual == {role: 12 * cents for role, cents in monthly.items()}
    assert annual["operating_assessment_revenue"] == 84_945_600
    assert 9 * annual["expense_plumbing"] + annual["expense_bank_fees"] == 73_932_672
    assert (
        annual["reserve_assessment_revenue"] + annual["reserve_interest_income"]
        == 31_331_712
    )
    assert 3 * annual["expense_roofing"] == 14_157_576

    # Income statement, totals by fund: month actual, month budget, year to
    # date actual, year to date budget.
    assert _fund_rows(january, "operating") == {
        "Revenue": (7_078_800, 7_078_800, 7_078_800, 7_078_800),
        "Expenses": (6_161_036, 6_161_056, 6_161_036, 6_161_056),
        "Net income": (917_764, 917_744, 917_764, 917_744),
    }
    assert _fund_rows(january, "reserve") == {
        "Revenue": (2_614_071, 2_610_976, 2_614_071, 2_610_976),
        "Expenses": (2_293_147, 1_179_798, 2_293_147, 1_179_798),
        "Net income": (320_924, 1_431_178, 320_924, 1_431_178),
    }
    assert _fund_rows(february, "operating") == {
        "Revenue": (7_078_800, 7_078_800, 14_157_600, 14_157_600),
        "Expenses": (6_161_036, 6_161_056, 12_322_072, 12_322_112),
        "Net income": (917_764, 917_744, 1_835_528, 1_835_488),
    }
    assert _fund_rows(february, "reserve") == {
        "Revenue": (2_620_970, 2_610_976, 5_235_041, 5_221_952),
        "Expenses": (0, 1_179_798, 2_293_147, 2_359_596),
        "Net income": (2_620_970, 1_431_178, 2_941_894, 2_862_356),
    }
    # In January, Pool is 2,952.95 against 6,842.84, Plumbing 10,908.17
    # against 6,842.84 and Paving 22,931.47 against 3,932.66.
    for role, actual, planned in (
        ("expense_pool", 295_295, 684_284),
        ("expense_plumbing", 1_090_817, 684_284),
        ("expense_paving", 2_293_147, 393_266),
    ):
        figures = january.income[role]
        assert (figures.month_actual_cents, figures.month_budget_cents) == (
            actual,
            planned,
        ), role

    # Balance sheet: total assets, total liabilities, fund balance
    # accounts, net income for the year so far, fund balance at the end.
    assert _balance_sheet_row(january, "operating") == (
        25_446_534,
        10_371_170,
        14_157_600,
        917_764,
        15_075_364,
    )
    assert _balance_sheet_row(january, "reserve") == (
        81_056_565,
        509_241,
        80_226_400,
        320_924,
        80_547_324,
    )
    assert _balance_sheet_row(february, "operating") == (
        26_576_793,
        10_583_665,
        14_157_600,
        1_835_528,
        15_993_128,
    )
    assert _balance_sheet_row(february, "reserve") == (
        83_168_294,
        0,
        80_226_400,
        2_941_894,
        83_168_294,
    )
    # "Results of earlier years" is zero in both months.
    for want in (january, february):
        assert want.position.prior_years_net == {"operating": 0, "reserve": 0}

    # Age: units owing, 0 to 30 days, older, units in credit, credit,
    # operating vendors owed, 0 to 30 days, reserve vendors owed, 0 to 30
    # days.
    assert _age_row(january) == (
        4,
        138_800,
        0,
        198,
        6_870_600,
        18,
        3_500_570,
        1,
        509_241,
    )
    assert _age_row(february) == (5, 173_500, 0, 193, 6_697_100, 25, 3_886_565, 0, 0)
    # The rows of the owners' statement at the end of February are the 198
    # units that owe or are in credit.
    assert len(february.receivables) == 198


def test_the_second_oracle_shares_nothing_with_the_code_it_checks() -> None:
    """`world/oracle_statements.py` imports nothing from `ledger`,
    `actions`, `django`, `world.replay` or `world.budget`: it imports from
    the standard library and from the first oracle, and nothing else."""
    source = (SERVER_ROOT / "world" / "oracle_statements.py").read_text()
    imported: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "a relative import"
            assert node.module is not None
            imported.add(node.module)
    assert imported == {"calendar", "dataclasses", "datetime", "world.oracle"}
    for banned in ("ledger", "actions", "django", "world.replay", "world.budget"):
        assert not any(
            name == banned or name.startswith(f"{banned}.") for name in imported
        ), banned
    # Nothing is loaded by name at run time either.
    for word in ("import_module", "__import__", "importlib"):
        assert word not in source
    assert oracle_statements.__file__ == str(
        SERVER_ROOT / "world" / "oracle_statements.py"
    )
    # The other copy of the budget rule does not import this one either.
    budget_source = (SERVER_ROOT / "world" / "budget.py").read_text()
    for node in ast.walk(ast.parse(budget_source)):
        if isinstance(node, ast.ImportFrom):
            assert node.module == "typing"
        assert not isinstance(node, ast.Import)
