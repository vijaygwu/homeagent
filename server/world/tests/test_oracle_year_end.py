"""The oracles' year end (L9-17 of docs/specs/m1-9-year-end.md): each
year's result is carried into the fund balances, from the two files alone.

Nothing here reads a database. The figures of the full world are the ones
under "What the founder should see" in the spec, worked out by a script of
the founder's session that shares no code with the repository. The figures
of the hand-written world are worked out by hand, in the comments below.
"""

import datetime
from typing import Any

import pytest

from world.oracle import expected, expected_year_end
from world.oracle_statements import expected_statements
from world.tests.conftest import Written
from world.tests.test_oracle import (
    WORLD,
    _assessment,
    _bank_line,
    _invoice,
    _payment,
    _transfer,
)

# The sixteen revenue and expense roles by fund, written out here and not
# imported from the oracle under test.
OPERATING_RESULT_ROLES = (
    "operating_assessment_revenue",
    "expense_landscaping",
    "expense_pool",
    "expense_janitorial",
    "expense_pest_control",
    "expense_plumbing",
    "expense_electrical",
    "expense_hvac",
    "expense_general_handyman",
    "expense_tree_service",
    "expense_bank_fees",
)
RESERVE_RESULT_ROLES = (
    "reserve_assessment_revenue",
    "reserve_interest_income",
    "expense_roofing",
    "expense_painting",
    "expense_paving",
)
FUND_ROLES = {"operating": OPERATING_RESULT_ROLES, "reserve": RESERVE_RESULT_ROLES}
BALANCE_ROLES = {
    "operating": "operating_fund_balance",
    "reserve": "reserve_fund_balance",
}

# "What the founder should see", for `assoc-001` at full scale and seed 1,
# in cents: (operating fund, reserve fund).
OPENING = (14_157_600, 80_226_400)
RESULT_2025 = (11_013_180, 23_916_240)
ONCE_2025_IS_CLOSED = (25_170_780, 104_142_640)
RESULT_2026 = (11_565_225, 16_588_672)
ONCE_2026_IS_CLOSED = (36_736_005, 120_731_312)
# The whole company, 50 associations: revenue less expenses of each year.
COMPANY_2025 = (170_075_429, 353_229_441)
COMPANY_2026 = (175_957_072, 365_669_957)

# The 26 balances of `assoc-001` at each month end of 2025, a debit
# positive, as `expected` returned them at the first commit of the branch
# `m1-9-year-end`, 817204a, before this child changed the oracle: computed
# there by the unchanged function and written here. The roles are in the
# order the oracle gives them.
PINNED_ROLES = (
    "operating_cash",
    "reserve_cash",
    "assessments_receivable",
    "prepaid_assessments",
    "due_to_reserve",
    "due_from_operating",
    "expense_bank_fees",
    "reserve_interest_income",
    "operating_assessment_revenue",
    "reserve_assessment_revenue",
    "operating_payable",
    "reserve_payable",
    "operating_fund_balance",
    "reserve_fund_balance",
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
)
PINNED_2025: dict[str, tuple[int, ...]] = {
    "2025-01-31": (
        25_307_734,
        81_056_565,
        138_800,
        -6_870_600,
        0,
        0,
        2_500,
        -254_471,
        -7_078_800,
        -2_359_600,
        -3_500_570,
        -509_241,
        -14_157_600,
        -80_226_400,
        643_483,
        295_295,
        974_642,
        682_737,
        1_090_817,
        648_925,
        717_177,
        820_963,
        284_497,
        0,
        0,
        2_293_147,
    ),
    "2025-02-28": (
        26_403_293,
        83_168_294,
        173_500,
        -6_697_100,
        0,
        0,
        5_000,
        -515_841,
        -14_157_600,
        -4_719_200,
        -3_886_565,
        0,
        -14_157_600,
        -80_226_400,
        1_371_221,
        851_065,
        1_712_467,
        1_867_320,
        1_895_547,
        1_276_679,
        1_243_893,
        1_626_287,
        472_593,
        0,
        0,
        2_293_147,
    ),
    "2025-03-31": (
        26_910_824,
        85_795_881,
        173_500,
        -6_835_900,
        0,
        0,
        7_500,
        -783_828,
        -21_236_400,
        -7_078_800,
        -3_337_528,
        0,
        -14_157_600,
        -80_226_400,
        1_805_874,
        1_488_540,
        2_337_962,
        3_232_075,
        2_506_791,
        1_580_779,
        2_285_080,
        1_931_144,
        1_307_359,
        0,
        0,
        2_293_147,
    ),
    "2025-04-30": (
        28_741_521,
        88_431_701,
        173_500,
        -6_766_500,
        0,
        0,
        10_000,
        -1_060_048,
        -28_315_200,
        -9_438_400,
        -4_319_859,
        0,
        -14_157_600,
        -80_226_400,
        2_539_181,
        2_307_062,
        3_231_792,
        4_506_178,
        2_766_159,
        2_139_906,
        3_052_002,
        2_362_142,
        1_729_716,
        0,
        0,
        2_293_147,
    ),
    "2025-05-31": (
        29_145_845,
        91_075_780,
        312_300,
        -6_523_600,
        0,
        0,
        12_500,
        -1_344_527,
        -35_394_000,
        -11_798_000,
        -4_188_116,
        0,
        -14_157_600,
        -80_226_400,
        3_556_743,
        3_287_760,
        3_537_818,
        5_460_565,
        3_438_302,
        2_398_130,
        3_738_441,
        3_048_827,
        2_326_085,
        0,
        0,
        2_293_147,
    ),
    "2025-06-30": (
        28_487_359,
        93_728_144,
        381_700,
        -6_211_300,
        0,
        0,
        15_000,
        -1_637_291,
        -42_472_800,
        -14_157_600,
        -2_993_564,
        -553_046,
        -14_157_600,
        -80_226_400,
        4_802_371,
        3_683_429,
        4_416_382,
        6_079_830,
        4_141_984,
        2_702_682,
        4_753_479,
        3_469_556,
        2_901_492,
        553_046,
        0,
        2_293_147,
    ),
    "2025-07-31": (
        29_791_315,
        95_834_040,
        520_500,
        -6_280_700,
        0,
        0,
        17_500,
        -1_936_633,
        -49_551_600,
        -16_517_200,
        -3_449_154,
        0,
        -14_157_600,
        -80_226_400,
        5_470_923,
        4_548_930,
        4_477_464,
        6_615_850,
        4_886_526,
        3_892_012,
        5_248_869,
        4_179_328,
        3_789_837,
        553_046,
        0,
        2_293_147,
    ),
    "2025-08-31": (
        30_848_558,
        98_382_985,
        624_600,
        -6_315_400,
        0,
        0,
        20_000,
        -2_243_936,
        -56_630_400,
        -18_876_800,
        -3_658_036,
        0,
        -14_157_600,
        -80_226_400,
        5_900_377,
        5_463_643,
        4_877_287,
        7_790_713,
        5_969_430,
        4_941_773,
        5_492_945,
        4_496_146,
        4_335_964,
        671_004,
        0,
        2_293_147,
    ),
    "2025-09-30": (
        32_474_009,
        101_058_245,
        589_900,
        -6_176_600,
        0,
        0,
        22_500,
        -2_559_596,
        -63_709_200,
        -21_236_400,
        -4_469_823,
        -173_357,
        -14_157_600,
        -80_226_400,
        6_378_942,
        6_422_355,
        5_260_254,
        8_873_215,
        6_470_991,
        5_040_468,
        6_398_037,
        5_296_894,
        5_285_658,
        844_361,
        0,
        2_293_147,
    ),
    "2025-10-31": (
        31_173_161,
        103_567_987,
        416_400,
        -5_794_900,
        0,
        0,
        25_000,
        -2_883_095,
        -70_788_000,
        -23_596_000,
        -2_459_410,
        -2_359_599,
        -14_157_600,
        -80_226_400,
        7_313_715,
        7_987_823,
        5_868_777,
        8_937_997,
        7_189_445,
        5_797_833,
        7_610_488,
        5_346_519,
        5_532_752,
        2_439_021,
        764_939,
        2_293_147,
    ),
    "2025-11-30": (
        31_918_034,
        103_809_975,
        451_100,
        -5_378_500,
        0,
        0,
        27_500,
        -3_207_608,
        -77_866_800,
        -25_955_600,
        -2_737_618,
        0,
        -14_157_600,
        -80_226_400,
        8_282_162,
        8_633_321,
        6_742_144,
        9_262_103,
        8_022_386,
        6_696_344,
        8_310_678,
        5_807_621,
        5_987_125,
        2_439_021,
        764_939,
        2_375_673,
    ),
    "2025-12-31": (
        34_047_559,
        105_902_967,
        687_060,
        -5_702_945,
        0,
        0,
        30_000,
        -3_540_272,
        -84_945_600,
        -28_315_200,
        -3_860_894,
        -1_760_327,
        -14_157_600,
        -80_226_400,
        8_582_458,
        9_663_471,
        7_186_085,
        10_027_582,
        9_017_440,
        6_726_389,
        9_131_257,
        6_768_317,
        6_799_421,
        3_038_293,
        2_525_266,
        2_375_673,
    ),
}


def _result(lines: dict[str, int], fund: str) -> int:
    """A fund's revenue less its expenses, from the lines of a closing
    entry: the sum of its revenue and expense lines. A revenue account is
    closed by a debit and an expense account by a credit, so the sum is
    positive for a year that earned more than it spent."""
    return sum(lines.get(role, 0) for role in FUND_ROLES[fund])


def _fund_balances(found: dict[str, int]) -> tuple[int, int]:
    """The two fund balance roles, on their natural side."""
    return -found["operating_fund_balance"], -found["reserve_fund_balance"]


# --- A hand-written world of two units, two vendors and two years ----------------
#
# `assoc-001` opens with 50,000 of operating cash and 90,000 of reserve
# cash. In file order: by date, then type.
#
# 2025. Both units are billed 10,000 on January 1, 2,500 of it for the
# reserve fund: 15,000 of operating revenue and 5,000 of reserve revenue.
# 5,000 is moved to the reserve account in February and the first unit
# pays in March: neither earns or spends anything. A plumbing invoice of
# 4,000 is the operating fund's, and a roofing invoice of 9,000 the reserve
# fund's. In June the bank takes a fee of 25 and pays interest of 40.
#   operating: 15,000 - 4,000 - 25 = 10,975
#   reserve:    5,000 + 40 - 9,000 = -3,960, a loss
#
# 2026. Both units are billed again on January 1. A landscaping invoice of
# 6,000 in February, a fee of 25 and interest of 41 at the end of
# February, and a painting invoice of 1,000 in May.
#   operating: 15,000 - 6,000 - 25 = 8,975
#   reserve:    5,000 + 41 - 1,000 = 4,041
#
# The one event of `assoc-002` is another association's.
TWO_YEARS: list[dict[str, Any]] = [
    _assessment(1, "2025-01-01", "unit-001-0001", "2025"),
    _assessment(2, "2025-01-01", "unit-001-0002", "2025"),
    _assessment(3, "2025-01-01", "unit-002-0001", "2025"),
    _transfer(1, "2025-02-25", 5_000),
    _invoice(1, "2025-03-10", "vendor-001", "INV-A", "plumbing", "operating", 4_000),
    _payment(1, "2025-03-12", "unit-001-0001", 10_000, "check"),
    _invoice(2, "2025-06-15", "vendor-002", "INV-B", "roofing", "reserve", 9_000),
    _bank_line(1, "2025-06-30", "operating", "fee", 25, "FEE-2025-06"),
    _bank_line(2, "2025-06-30", "reserve", "interest", 40, "INT-2025-06"),
    _assessment(4, "2026-01-01", "unit-001-0001", "2026"),
    _assessment(5, "2026-01-01", "unit-001-0002", "2026"),
    _invoice(3, "2026-02-10", "vendor-001", "INV-C", "landscaping", "operating", 6_000),
    _bank_line(3, "2026-02-28", "operating", "fee", 25, "FEE-2026-02"),
    _bank_line(4, "2026-02-28", "reserve", "interest", 41, "INT-2026-02"),
    _invoice(4, "2026-05-05", "vendor-002", "INV-D", "painting", "reserve", 1_000),
]
# The closing entry of each year, a debit positive: every revenue account
# is debited what it earned and every expense account credited what it
# spent, and each fund balance account takes the difference. The reserve
# fund's loss of 2025 is a debit on its balance account.
CLOSE_OF_2025 = {
    "operating_assessment_revenue": 15_000,
    "expense_plumbing": -4_000,
    "expense_bank_fees": -25,
    "operating_fund_balance": -10_975,
    "reserve_assessment_revenue": 5_000,
    "reserve_interest_income": 40,
    "expense_roofing": -9_000,
    "reserve_fund_balance": 3_960,
}
CLOSE_OF_2026 = {
    "operating_assessment_revenue": 15_000,
    "expense_landscaping": -6_000,
    "expense_bank_fees": -25,
    "operating_fund_balance": -8_975,
    "reserve_assessment_revenue": 5_000,
    "reserve_interest_income": 41,
    "expense_painting": -1_000,
    "reserve_fund_balance": -4_041,
}


def _hand_written_year_end() -> None:
    """The hand-written world: the lines of each year's closing entry, and
    the first year's result in the fund balance roles from the first day of
    the second."""
    for year, lines in ((2025, CLOSE_OF_2025), (2026, CLOSE_OF_2026)):
        found = expected_year_end(WORLD, TWO_YEARS, "assoc-001", year)
        assert found == lines, year
        # No role with nothing to close, and each fund's lines sum to zero.
        assert all(found.values())
        for fund, roles in FUND_ROLES.items():
            assert (
                sum(found.get(role, 0) for role in roles) == -found[BALANCE_ROLES[fund]]
            )
    assert _result(CLOSE_OF_2025, "operating") == 10_975
    assert _result(CLOSE_OF_2025, "reserve") == -3_960
    assert _result(CLOSE_OF_2026, "operating") == 8_975
    assert _result(CLOSE_OF_2026, "reserve") == 4_041

    # Through the last day of 2025 nothing is closed: the fund balance
    # accounts hold what they opened with and the year's revenue and
    # expenses are in their own accounts.
    before = expected(WORLD, TWO_YEARS, "assoc-001", datetime.date(2025, 12, 31))
    assert _fund_balances(before.balances) == (50_000, 90_000)
    assert before.balances["operating_assessment_revenue"] == -15_000
    assert before.balances["expense_roofing"] == 9_000
    assert before.balances["reserve_interest_income"] == -40

    # On the first day of 2026 the year 2025 is closed: its 10,975 is in
    # the operating fund's balance and its loss of 3,960 has lowered the
    # reserve fund's, and the revenue and expense accounts hold that one
    # day of 2026 alone, which is the two assessments.
    first_day = expected(WORLD, TWO_YEARS, "assoc-001", datetime.date(2026, 1, 1))
    assert _fund_balances(first_day.balances) == (50_000 + 10_975, 90_000 - 3_960)
    assert first_day.balances["operating_assessment_revenue"] == -15_000
    assert first_day.balances["reserve_assessment_revenue"] == -5_000
    for role in ("expense_plumbing", "expense_roofing", "expense_bank_fees"):
        assert first_day.balances[role] == 0, role
    assert first_day.balances["reserve_interest_income"] == 0

    # At the end of March 2026 the fund balances are the same, and the
    # year so far is 2026's own: the invoice of February, its fee and its
    # interest, and nothing of 2025 or of May.
    march = expected(WORLD, TWO_YEARS, "assoc-001", datetime.date(2026, 3, 31))
    assert _fund_balances(march.balances) == (60_975, 86_040)
    assert {
        role: cents
        for role, cents in march.balances.items()
        if role in (*OPERATING_RESULT_ROLES, *RESERVE_RESULT_ROLES) and cents
    } == {
        "operating_assessment_revenue": -15_000,
        "expense_landscaping": 6_000,
        "expense_bank_fees": 25,
        "reserve_assessment_revenue": -5_000,
        "reserve_interest_income": -41,
    }
    # What is not revenue, an expense or a fund balance is as it adds up
    # from the first event, year end or not: the cash of both years.
    assert march.balances["operating_cash"] == 50_000 + 10_000 - 5_000 - 25 - 25
    assert march.balances["reserve_cash"] == 90_000 + 5_000 + 40 + 41
    assert sum(march.balances.values()) == 0

    # On the first day of 2027 both years are closed.
    after = expected(WORLD, TWO_YEARS, "assoc-001", datetime.date(2027, 1, 1))
    assert _fund_balances(after.balances) == (
        50_000 + 10_975 + 8_975,
        90_000 - 3_960 + 4_041,
    )
    assert not any(
        after.balances[role]
        for role in (*OPERATING_RESULT_ROLES, *RESERVE_RESULT_ROLES)
    )
    assert sum(after.balances.values()) == 0


def _founders_figures(full_world: Written) -> None:
    """The first table of "What the founder should see" and the company's
    four totals, on the full world for seed 1."""
    world = full_world.world
    by_association: dict[str, list[dict[str, Any]]] = {
        association["key"]: [] for association in world["associations"]
    }
    for event in full_world.events:
        by_association[event["association"]].append(event)
    assert len(by_association) == 50
    mine = by_association["assoc-001"]

    def as_of(day: datetime.date) -> tuple[int, int]:
        return _fund_balances(expected(world, mine, "assoc-001", day).balances)

    # The fund balance accounts: as the ledger opens, once 2025 is closed
    # and once 2026 is closed.
    assert as_of(datetime.date(2025, 1, 1)) == OPENING
    assert as_of(datetime.date(2025, 12, 31)) == OPENING
    assert as_of(datetime.date(2026, 1, 1)) == ONCE_2025_IS_CLOSED
    assert as_of(datetime.date(2026, 12, 31)) == ONCE_2025_IS_CLOSED
    assert as_of(datetime.date(2027, 1, 1)) == ONCE_2026_IS_CLOSED
    # Each year's result, which is the sum of the fund's revenue and
    # expense lines of that year's closing entry.
    for year, of_year in ((2025, RESULT_2025), (2026, RESULT_2026)):
        lines = expected_year_end(world, mine, "assoc-001", year)
        assert (_result(lines, "operating"), _result(lines, "reserve")) == of_year
        assert (
            -lines["operating_fund_balance"],
            -lines["reserve_fund_balance"],
        ) == of_year
        assert sum(lines.values()) == 0
    # The table adds up, row by row.
    for place in (0, 1):
        assert OPENING[place] + RESULT_2025[place] == ONCE_2025_IS_CLOSED[place]
        assert (
            ONCE_2025_IS_CLOSED[place] + RESULT_2026[place]
            == (ONCE_2026_IS_CLOSED[place])
        )

    # The second oracle: for January 2026 nothing is left as a result of
    # earlier years, and the fund balance accounts hold it.
    world_events = [event for event in mine if event["date"] <= "2026-01-31"]
    january = expected_statements(world, world_events, "assoc-001", "2026-01")
    assert january.prior_years_net == {"operating": 0, "reserve": 0}
    assert (
        january.position["operating_fund_balance"],
        january.position["reserve_fund_balance"],
    ) == ONCE_2025_IS_CLOSED

    # The whole company: each year's result by fund, and no fund of any
    # association with a loss in either year.
    for year, totals in ((2025, COMPANY_2025), (2026, COMPANY_2026)):
        company = [0, 0]
        for key, events in by_association.items():
            lines = expected_year_end(world, events, key, year)
            for place, fund in enumerate(("operating", "reserve")):
                result = _result(lines, fund)
                assert result > 0, (key, year, fund)
                assert lines[BALANCE_ROLES[fund]] == -result, (key, year, fund)
                company[place] += result
        assert tuple(company) == totals, year


def _figures_of_2025_did_not_move(full_world: Written) -> None:
    """`expected` for a day of 2025 returns what it returned before this
    child: the 26 balances of `assoc-001` at each of the twelve month ends
    of 2025 are the ones pinned above."""
    mine = [event for event in full_world.events if event["association"] == "assoc-001"]
    assert len(PINNED_ROLES) == 26 and len(PINNED_2025) == 12
    for day, pinned in PINNED_2025.items():
        found = expected(
            full_world.world, mine, "assoc-001", datetime.date.fromisoformat(day)
        ).balances
        assert tuple(found) == PINNED_ROLES, day
        assert tuple(found.values()) == pinned, day


def test_oracle_year_end_figures(full_world: Written) -> None:
    """protects=the independent calculation carries each year's result into
    the fund balances, a loss included;
    fails_when=a figure differs from the founder's or from the hand-worked
    one, or a 2025 figure moved;
    no_claim=seed 1 and a hand-written world, no database.
    """
    _founders_figures(full_world)
    _hand_written_year_end()
    _figures_of_2025_did_not_move(full_world)


def test_expected_year_end_on_a_hand_written_world() -> None:
    """On a hand-written world of two units, two vendors and two years,
    `expected_year_end` gives the lines worked out by hand, a loss in the
    reserve fund among them, and `expected` for a day of the second year
    holds the first year's result in the fund balance roles."""
    _hand_written_year_end()


def test_expected_year_end_reads_one_year_of_one_association() -> None:
    """The closing entry of a year is made of that year's events of that
    association alone: another association's are passed over, a year with
    no event has no line, and a day outside the year is not in it."""
    # The other association's one assessment of 2025, and nothing in 2026.
    assert expected_year_end(WORLD, TWO_YEARS, "assoc-002", 2025) == {
        "operating_assessment_revenue": 7_500,
        "reserve_assessment_revenue": 2_500,
        "operating_fund_balance": -7_500,
        "reserve_fund_balance": -2_500,
    }
    assert expected_year_end(WORLD, TWO_YEARS, "assoc-002", 2026) == {}
    assert expected_year_end(WORLD, TWO_YEARS, "assoc-001", 2024) == {}
    assert expected_year_end(WORLD, TWO_YEARS, "assoc-001", 2027) == {}
    # The first and the last day of a year are in it, and the days on
    # either side are not.
    edges = [
        _invoice(1, "2024-12-31", "vendor-001", "INV-1", "pool", "operating", 1),
        _invoice(2, "2025-01-01", "vendor-001", "INV-2", "pool", "operating", 20),
        _invoice(3, "2025-12-31", "vendor-001", "INV-3", "pool", "operating", 300),
        _invoice(4, "2026-01-01", "vendor-001", "INV-4", "pool", "operating", 4_000),
    ]
    assert expected_year_end(WORLD, edges, "assoc-001", 2025) == {
        "expense_pool": -320,
        "operating_fund_balance": 320,
    }
    assert expected_year_end(WORLD, edges, "assoc-001", 2026) == {
        "expense_pool": -4_000,
        "operating_fund_balance": 4_000,
    }
    # `expected` draws the line in the same place: on the last day of 2025
    # the invoice of 2024 is closed and the two of 2025 are not.
    last_day = expected(WORLD, edges, "assoc-001", datetime.date(2025, 12, 31))
    assert last_day.balances["expense_pool"] == 320
    assert _fund_balances(last_day.balances) == (50_000 - 1, 90_000)
    # An association the world does not hold is refused, as `expected`
    # refuses it.
    with pytest.raises(StopIteration):
        expected_year_end(WORLD, TWO_YEARS, "assoc-999", 2025)
    with pytest.raises(StopIteration):
        expected(WORLD, TWO_YEARS, "assoc-999", datetime.date(2025, 12, 31))


def test_a_fund_with_nothing_to_close_has_no_line() -> None:
    """A fund that earned and spent nothing in a year has no line in that
    year's closing entry, and a fund that spent exactly what it earned has
    its revenue and expense lines and no line on its balance account."""
    no_reserve_share = {
        **_assessment(1, "2025-01-01", "unit-001-0001", "2025"),
        "reserve_cents": 0,
    }
    assert expected_year_end(WORLD, [no_reserve_share], "assoc-001", 2025) == {
        "operating_assessment_revenue": 10_000,
        "operating_fund_balance": -10_000,
    }
    # The reserve fund earns 2,500 and spends 2,500.
    even = [
        _assessment(1, "2025-01-01", "unit-001-0001", "2025"),
        _invoice(1, "2025-04-01", "vendor-002", "INV-1", "paving", "reserve", 2_500),
    ]
    assert expected_year_end(WORLD, even, "assoc-001", 2025) == {
        "operating_assessment_revenue": 7_500,
        "operating_fund_balance": -7_500,
        "reserve_assessment_revenue": 2_500,
        "expense_paving": -2_500,
    }
    # And then nothing moves into that fund's balance.
    later = expected(WORLD, even, "assoc-001", datetime.date(2026, 6, 30))
    assert _fund_balances(later.balances) == (50_000 + 7_500, 90_000)
