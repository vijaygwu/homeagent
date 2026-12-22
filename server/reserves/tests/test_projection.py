"""The arithmetic of a reserve plan (docs/specs/f1-reserve-fund-planner.md,
criteria 1 to 12, 15 and 16). No test here touches a database.

The expected amounts are written as the spec writes them, as text, and are
worked out nowhere in this file.
"""

import ast
import json
from pathlib import Path
from typing import Any, cast

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from reserves import projection
from reserves.projection import (
    Charge,
    Inputs,
    Plan,
    ProjectedYear,
    Projection,
    Refused,
    Start,
    check,
    divided,
    grown,
    work_out,
    year_rows,
)
from reserves.tests.planning import (
    billed,
    cents,
    example_inputs,
    example_plan,
    example_start,
    thing,
)

NO_OPTIONS: dict[str, Any] = {
    "raise_dues": None,
    "special_assessment": None,
    "wait": None,
}


def _closing(result: Projection, year: int) -> int:
    return _year(result, year)["closing_cents"]


def _year(result: Projection, year: int) -> ProjectedYear:
    (found,) = [row for row in result["years"] if row["year"] == year]
    return found


def _raised(inputs: Inputs, start: Start) -> Charge:
    result = work_out(inputs, start)["raise_dues"]
    assert result is not None
    return result


def _special(inputs: Inputs, start: Start) -> Charge:
    result = work_out(inputs, start)["special_assessment"]
    assert result is not None
    return result


def _raise_of(amount: int | None, from_year: int = 2027) -> dict[str, Any]:
    return {
        **NO_OPTIONS,
        "raise_dues": {"from_year": from_year, "yearly_cents": amount},
    }


def _special_of(amount: int | None, year: int = 2029) -> dict[str, Any]:
    return {
        **NO_OPTIONS,
        "special_assessment": {
            "year": year,
            "amount_cents": amount,
            "document_id": None,
            "section_number": None,
        },
    }


# --- The worked example ---------------------------------------------------------

THINGS = """
Roofing  | 2029 | 95,543.50
Paving   | 2029 | 36,975.40
Painting | 2030 | 28,533.19
"""

YEARS = """
2026 | 78,120.70  | 1,171.81 | 14,436.00 | 0.00       | 93,728.51  | 78,120.70
2027 | 93,728.51  | 1,405.93 | 14,436.00 | 0.00       | 109,570.44 | 93,728.51
2028 | 109,570.44 | 1,643.56 | 14,436.00 | 0.00       | 125,650.00 | 109,570.44
2029 | 125,650.00 | 1,884.75 | 14,436.00 | 132,518.90 | 9,451.85   | (6,868.90)
2030 | 9,451.85   | 141.78   | 14,436.00 | 28,533.19  | (4,503.56) | (19,081.34)
2031 | (4,503.56) | 0.00     | 14,436.00 | 0.00       | 9,932.44   | (4,503.56)
2032 | 9,932.44   | 148.99   | 14,436.00 | 0.00       | 24,517.43  | 9,932.44
2033 | 24,517.43  | 367.76   | 14,436.00 | 0.00       | 39,321.19  | 24,517.43
2034 | 39,321.19  | 589.82   | 14,436.00 | 0.00       | 54,347.01  | 39,321.19
2035 | 54,347.01  | 815.21   | 14,436.00 | 0.00       | 69,598.22  | 54,347.01
"""


def _cells(table: str) -> list[list[str]]:
    return [
        [cell.strip() for cell in line.split("|")]
        for line in table.strip().splitlines()
    ]


def test_the_worked_example_comes_out_to_the_cent() -> None:
    """protects=a board reads the figures the spec works out by hand
    (criterion 1);
    fails_when=any cell of the two tables, or either closing of the same
    costs not raised, is a cent off;
    no_claim=the figures the typed numbers rest on are right.
    """
    plan = work_out(example_inputs(), example_start())
    names = [item["name"] for item in plan["inputs"]["components"]]
    worked = [
        [names[item["component"]], str(row["year"]), item["cents"]]
        for row in plan["as_it_is"]["years"]
        for item in row["work"]
    ]
    assert worked == [
        [name, year, cents(amount)] for name, year, amount in _cells(THINGS)
    ]
    assert [
        [
            str(row["year"]),
            row["opening_cents"],
            row["interest_cents"],
            row["contribution_cents"],
            row["work_cents"],
            row["closing_cents"],
            row["before_dues_cents"],
        ]
        for row in plan["as_it_is"]["years"]
    ] == [[year, *map(cents, amounts)] for year, *amounts in _cells(YEARS)]

    flat = work_out(example_inputs(cost_change_bps=0), example_start())["as_it_is"]
    assert _closing(flat, 2029) == cents("48,550.15")
    assert _closing(flat, 2030) == cents("44,738.20")
    assert flat["lowest"] == {"year": 2030, "cents": cents("44,738.20")}


def test_the_three_options_of_the_founders_table() -> None:
    """protects=the five rows of the table a board compares (criterion 1);
    fails_when=what a home pays, what the roof costs, the lowest year or
    the last closing of an option is a cent off;
    no_claim=one option is better than another.
    """
    plan = work_out(example_inputs(), example_start())
    raised, special, wait = (
        plan["raise_dues"],
        plan["special_assessment"],
        plan["wait"],
    )
    assert raised is not None and special is not None and wait is not None
    assert raised["parts"] is not None and special["parts"] is not None
    ((raised_part,), (special_part,)) = raised["parts"], special["parts"]
    assert raised_part["part_cents"] == cents("9.68")
    assert raised_part["through_last_year_cents"] == cents("1,045.44")
    assert special_part["part_cents"] == cents("468.16")
    assert special_part["through_last_year_cents"] == cents("468.16")
    for option in (raised, special):
        assert _year(option, 2029)["work"][0]["cents"] == cents("95,543.50")
    assert _year(wait, 2032)["work"] == [{"component": 0, "cents": cents("118,793.84")}]
    assert wait["cost_before_cents"] == cents("95,543.50")
    assert wait["cost_after_cents"] == cents("118,793.84")
    assert wait["more_cents"] == cents("23,250.34")
    assert wait["by_cost_change_cents"] == cents("18,250.34")
    assert wait["by_waiting_cents"] == cents("5,000.00")
    assert raised["lowest"] == {"year": 2030, "cents": cents("5,000.42")}
    assert special["lowest"] == {"year": 2030, "cents": cents("5,000.09")}
    assert wait["lowest"] == {"year": 2032, "cents": cents("5,562.79")}
    assert _closing(raised, 2035) == cents("91,734.75")
    assert _closing(special, 2035) == cents("79,764.65")
    assert _closing(wait, 2035) == cents("49,777.75")


def test_the_plan_both_parts_are_built_from() -> None:
    """protects=the server sends what the page was drawn from;
    fails_when=any value of the shared example, or the order of its keys,
    differs from what is worked out from its own inputs and start;
    no_claim=the ids and the times in that file.
    """
    held = example_plan()
    again = work_out(held["inputs"], held["start"])
    assert json.dumps(again) == json.dumps(held)


# --- The rest of a year -----------------------------------------------------------

REST_OF_2025: dict[str, Any] = {
    "period": "2025-02",
    "as_of": "2025-02-28",
    "months_left": 10,
    "balance_cents": 83_168_294,
    "year_first_month": "2025-01",
    "year_billed_cents": 4_719_200,
}


def test_the_rest_of_a_year() -> None:
    """protects=a year that has begun is not counted twice (criterion 2);
    fails_when=the interest of ten months, what still comes in, or the
    closing is a cent off, for a fiscal year from January or from July, or
    a year billed once in its first month adds that bill again;
    no_claim=the bills of the months to come are sent.
    """
    inputs = example_inputs(
        contribution_yearly_cents=28_315_200,
        components=[thing("Roofing", 100, 2030, cost_year=2025)],
        **NO_OPTIONS,
    )
    first = work_out(inputs, example_start(**REST_OF_2025))["as_it_is"]["years"][0]
    assert (first["year"], first["first_month"], first["last_month"]) == (
        2025,
        "2025-03",
        "2025-12",
    )
    assert first["months"] == 10
    assert first["interest_cents"] == cents("10,396.04")
    assert first["contribution_cents"] == cents("235,960.00")
    assert first["closing_cents"] == cents("1,078,038.98")

    # The same months left of a fiscal year that starts in July.
    july = example_start(
        **{
            **REST_OF_2025,
            "period": "2025-08",
            "as_of": "2025-08-31",
            "year_first_month": "2025-07",
        }
    )
    rows = work_out(inputs, july)["as_it_is"]["years"]
    assert [rows[0][key] for key in ("year", "first_month", "last_month")] == [
        2025,
        "2025-09",
        "2026-06",
    ]
    assert rows[0]["closing_cents"] == cents("1,078,038.98")
    assert [rows[1][key] for key in ("year", "first_month", "last_month")] == [
        2026,
        "2026-07",
        "2027-06",
    ]
    # The second year has the whole of what was typed.
    assert rows[1]["contribution_cents"] == 28_315_200

    # Billed once, in January: nothing more comes in this year.
    once = example_start(**{**REST_OF_2025, "year_billed_cents": 28_315_200})
    rows = work_out(inputs, once)["as_it_is"]["years"]
    assert rows[0]["contribution_cents"] == 0
    assert rows[1]["contribution_cents"] == 28_315_200


def test_the_years_of_a_plan() -> None:
    """protects=each year is named by the calendar year it starts in;
    fails_when=a plan from the last month of a fiscal year starts anywhere
    but at the next, or one from any other month skips or repeats a month;
    no_claim=an association can change its fiscal year.
    """
    for first_month in range(1, 13):
        for months_left in range(12):
            start = example_start(
                year_first_month=f"2025-{first_month:02d}", months_left=months_left
            )
            rows = year_rows(start, 30)
            assert rows[0]["months"] == (months_left or 12)
            assert rows[0]["year"] == (2025 if months_left else 2026)
            following = None
            for row in rows:
                first = projection.month_number(row["first_month"])
                last = projection.month_number(row["last_month"])
                assert last - first + 1 == row["months"]
                assert following in (None, first)
                following = last + 1
            assert [row["year"] for row in rows] == list(
                range(rows[0]["year"], rows[0]["year"] + 30)
            )
            assert all(row["months"] == 12 for row in rows[1:])
            assert all(
                row["first_month"] == f"{row['year']}-{first_month:02d}"
                for row in rows[1:]
            )


# --- Whole cents ------------------------------------------------------------------


def test_the_file_holds_no_float() -> None:
    """protects=the same plan gives the same cents each time (criterion 3);
    fails_when=the file divides with anything but `//`, holds or names a
    float, or imports Django, a clock or the database;
    no_claim=what the callers do before and after it.
    """
    tree = ast.parse(Path(projection.__file__).read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        assert not isinstance(node, ast.Div)
        if isinstance(node, ast.Constant):
            assert not isinstance(node.value, float)
        if isinstance(node, ast.Name):
            assert node.id not in {"float", "round", "Decimal", "Fraction", "pow"}
        if isinstance(node, ast.Import):
            imported |= {name.name for name in node.names}
        if isinstance(node, ast.ImportFrom):
            imported.add(str(node.module))
        # A power below zero is a float: every one here is of a count of
        # years, and the property test below runs them all.
    assert imported == {"collections.abc", "typing"}


def test_a_half_cent_goes_up() -> None:
    """protects=one rule of rounding (criterion 5);
    fails_when=a half goes down or to the even cent, or a cost due in the
    year of its dollars is not what was typed;
    no_claim=amounts below zero are rounded: none is.
    """
    assert divided(936_310, 20) == 46_816
    assert [divided(n, 2) for n in (1, 3, 5)] == [1, 2, 3]
    assert [divided(n, 100) for n in (49, 50, 51, 149, 150)] == [0, 1, 1, 1, 2]
    assert grown(12_345, 1_999, 0) == 12_345
    inputs = example_inputs(components=[thing("Gate", 12_345, 2026)], **NO_OPTIONS)
    plan = work_out(inputs, example_start())["as_it_is"]
    assert _year(plan, 2026)["work_cents"] == 12_345


def test_no_interest_at_or_below_zero() -> None:
    """protects=a fund that owes earns nothing (criterion 6);
    fails_when=an opening of zero or below it has interest, or one of a
    whole cent and more is not asked;
    no_claim=what a bank charges a fund below zero.
    """
    inputs = example_inputs(
        interest_bps=2_000, components=[thing("Gate", 1, 2030)], **NO_OPTIONS
    )
    for balance, interest in ((-1_000, 0), (0, 0), (1_000, 200)):
        first = work_out(inputs, example_start(balance_cents=balance))["as_it_is"][
            "years"
        ][0]
        assert first["interest_cents"] == interest


# --- Things that come again, and waiting --------------------------------------------


def _work_of(result: Projection, place: int) -> dict[int, int]:
    return {
        row["year"]: item["cents"]
        for row in result["years"]
        for item in row["work"]
        if item["component"] == place
    }


def test_a_thing_that_comes_again() -> None:
    """protects=every round of a thing is counted, and what waiting adds is
    counted once (criteria 7 and 12);
    fails_when=a round is missing or doubled, a round after a wait keeps
    its old year, or what waiting adds is in a later round;
    no_claim=a thing lasts as long as was typed.
    """
    inputs = example_inputs(
        components=[
            thing("Painting", 100_000, 2027, every_years=3),
            thing("Gate", 500, 2028),
        ],
        cost_change_bps=1_000,
        raise_dues=None,
        special_assessment=None,
        wait={"until_year": 2029, "added_cents": 7},
    )
    plan = work_out(inputs, example_start())
    assert _work_of(plan["as_it_is"], 0) == {
        2027: 110_000,
        2030: 146_410,
        2033: 194_872,  # 1.1 to the 7th: 1.9487171
    }
    wait = plan["wait"]
    assert wait is not None
    assert _work_of(wait, 0) == {
        2029: 133_107,  # 133,100 and the 7 that waiting adds
        2032: 177_156,  # 1.1 to the 6th: 1.771561
        2035: 235_795,  # 1.1 to the 9th: 2.357947691
    }
    # The other thing has not moved.
    assert _work_of(plan["as_it_is"], 1) == _work_of(wait, 1) == {2028: 605}
    assert wait["cost_before_cents"] == 110_000
    assert wait["cost_after_cents"] == 133_107
    assert (wait["more_cents"], wait["by_cost_change_cents"]) == (23_107, 23_100)


def test_what_is_due_after_the_last_year() -> None:
    """protects=a thing left out of the figures is named;
    fails_when=one due after the last year is counted or is not listed,
    also where an option has no answer;
    no_claim=the last year is the right one to show.
    """
    inputs = example_inputs(
        components=[
            thing("Roofing", 100, 2029),
            thing("Pool", 10**9, 2036),
            thing("Gate", 5, 2035),
        ],
        cost_change_bps=0,
        raise_dues={"from_year": 2027, "yearly_cents": None},
        special_assessment=None,
        wait={"until_year": 2035, "added_cents": 0},
    )
    plan = work_out(inputs, example_start(balance_cents=-(10**9)))
    assert plan["raise_dues"] is not None and plan["wait"] is not None
    assert plan["raise_dues"]["none"] == "too_late"
    for result in (plan["as_it_is"], plan["raise_dues"], plan["wait"]):
        assert result["not_counted"] == [1]
    assert _work_of(plan["as_it_is"], 1) == {}
    assert _work_of(plan["as_it_is"], 2) == {2035: 5}


# --- What a home pays ---------------------------------------------------------------


def test_unequal_parts() -> None:
    """protects=the plan counts what would be billed (criterion 15);
    fails_when=homes billed 300.00 and 450.00 do not pay 416.67 and 625.00
    of 10,000.00, or the plan counts anything but their sum;
    no_claim=an association's documents divide it so.
    """
    start = example_start(**billed((12, 30_000), (8, 45_000)))
    special = _special(example_inputs(**_special_of(1_000_000)), start)
    assert special["parts"] is not None
    assert [
        (part["homes"], part["assessment_cents"], part["part_cents"])
        for part in special["parts"]
    ] == [(12, 30_000, cents("416.67")), (8, 45_000, cents("625.00"))]
    assert special["asked_cents"] == cents("10,000.00")
    assert special["counted_cents"] == cents("10,000.04")
    assert _year(special, 2029)["added_cents"] == cents("10,000.04")

    # Two bills that differ only in how much of them is for reserves are
    # bills of one amount: one line.
    bills = [
        {"homes": 3, "assessment_cents": 30_000, "reserve_cents": 1},
        {"homes": 9, "assessment_cents": 30_000, "reserve_cents": 2},
        {"homes": 8, "assessment_cents": 45_000, "reserve_cents": 1},
    ]
    again = _special(
        example_inputs(**_special_of(1_000_000)), example_start(bills=bills)
    )
    assert again["parts"] == special["parts"]


def test_a_raise_grows_from_the_amount_asked() -> None:
    """protects=a later year's bill is not worked out from a rounded one
    (criterion 9);
    fails_when=the fifth year's bill is 10.48, which is the rounded 9.68
    grown, and not 10.47;
    no_claim=a budget will raise the dues so.
    """
    start = example_start()
    inputs = example_inputs(contribution_change_bps=200, **_raise_of(232_200))
    raised = _raised(inputs, start)
    monthly = ["9.68", "9.87", "10.07", "10.27", "10.47"]
    assert [_year(raised, 2027 + after)["added_cents"] for after in range(5)] == [
        cents(amount) * 20 * 12 for amount in monthly
    ]
    assert _year(raised, 2031)["added_cents"] == cents("2,512.80")
    assert _year(raised, 2026)["added_cents"] == 0
    assert raised["parts"] is not None
    (part,) = raised["parts"]
    assert part["part_cents"] == cents("9.68")
    assert part["through_last_year_cents"] == cents("1,132.68")
    # The contribution beside it grows from what was typed as well.
    assert _year(raised, 2030)["contribution_cents"] == grown(1_443_600, 200, 4)


@pytest.mark.parametrize(
    ("latest_bill", "bills_a_year", "part", "counted"),
    [
        ("2025-12", 12, "9.68", "2,323.20"),
        ("2025-Q4", 4, "29.03", "2,322.40"),
        ("2025", 1, "116.10", "2,322.00"),
    ],
)
def test_the_part_is_of_one_bill(
    latest_bill: str, bills_a_year: int, part: str, counted: str
) -> None:
    """protects=a home billed by the quarter or the year reads one bill of
    that length (criterion 16);
    fails_when=a quarterly or a yearly bill is shown as a month's, or the
    year's bills are not all counted;
    no_claim=the day a bill is due.
    """
    start = example_start(latest_bill=latest_bill, bills_a_year=bills_a_year)
    raised = _raised(example_inputs(**_raise_of(232_200)), start)
    assert raised["parts"] is not None
    assert raised["parts"][0]["part_cents"] == cents(part)
    assert raised["parts"][0]["through_last_year_cents"] == (
        cents(part) * bills_a_year * 9
    )
    assert raised["counted_cents"] == cents(counted)


@pytest.mark.parametrize(
    "missing",
    [
        {"bills": None},
        {"bills": None, "latest_bill": None, "bills_a_year": None},
        {"bills": None, "latest_bill": None, "bills_a_year": None, "homes": 0},
    ],
)
def test_no_part_where_the_homes_bills_do_not_say(missing: dict[str, Any]) -> None:
    """protects=no home's part is guessed (criterion 15);
    fails_when=a part is given without a bill of every home, or the amount
    counted is not the amount asked, grown by the yearly change;
    no_claim=the page's sentence for each case.
    """
    start = example_start(**missing)
    special = _special(example_inputs(**_special_of(936_310)), start)
    assert special["parts"] is None
    assert special["counted_cents"] == 936_310
    raised = _raised(
        example_inputs(contribution_change_bps=200, **_raise_of(232_200)), start
    )
    assert raised["parts"] is None
    assert raised["counted_cents"] == 232_200
    assert _year(raised, 2031)["added_cents"] == 251_341  # × 1.02^4 = 251,340.75


# --- The least that does it -----------------------------------------------------------


def _is_enough(result: Projection, floor: int | None) -> bool:
    return all(row["closing_cents"] >= (floor or 0) for row in result["years"])


@pytest.mark.parametrize("floor", [500_000, 0, None])
@pytest.mark.parametrize("bills", [((20, 36_500),), ((12, 30_000), (8, 45_000))])
@pytest.mark.parametrize("option", [_raise_of, _special_of])
def test_the_least_does_it_and_a_cent_less_does_not(
    floor: int | None, bills: tuple[tuple[int, int], ...], option: Any
) -> None:
    """protects=the number people will repeat is the smallest there is
    (criterion 8);
    fails_when=a year ends below the floor with the least, or with one cent
    less none does;
    no_claim=the least is enough for a home that never pays.
    """
    start = example_start(**billed(*bills))
    key = "raise_dues" if option is _raise_of else "special_assessment"

    def asked(cents: int | None) -> Any:
        inputs = example_inputs(floor_cents=floor, **option(cents))
        return cast(dict[str, Any], work_out(inputs, start))[key]

    found = asked(None)
    assert found is not None and found["none"] is None
    assert found["worked_out"] is True
    least = found["asked_cents"]
    assert least is not None and least > 0
    assert _is_enough(found, floor)
    assert asked(least) == {**found, "worked_out": False}
    less = asked(least - 1)
    assert less is not None and not _is_enough(less, floor)


def test_the_least_of_the_example() -> None:
    """protects=the two amounts of the spec's table (criterion 8);
    fails_when=the least asked for or counted is a cent off;
    no_claim=what the documents let a board charge.
    """
    plan = work_out(example_inputs(), example_start())
    assert plan["raise_dues"] is not None and plan["special_assessment"] is not None
    assert plan["raise_dues"]["asked_cents"] == cents("2,322.00")
    assert plan["raise_dues"]["counted_cents"] == cents("2,323.20")
    assert plan["special_assessment"]["asked_cents"] == cents("9,363.10")
    assert plan["special_assessment"]["counted_cents"] == cents("9,363.20")


@pytest.mark.parametrize("option", [_raise_of, _special_of])
@pytest.mark.parametrize(
    ("cost", "least"),
    [
        (500_000_000_000, 500_000_000_000),
        (1_000_000_000_000, 1_000_000_000_000),
        (1_000_000_000_001, None),
    ],
)
def test_a_least_of_billions_is_found(
    option: Any, cost: int, least: int | None
) -> None:
    """protects=a very large least is found as a small one is (criterion 8);
    fails_when=the search ends below ten billion dollars, so that a least
    between one billion and ten is out of reach or a cent off, or it goes
    past them;
    no_claim=that a board can raise it.
    """
    # Nothing else comes in, and no home's part rounds the amount.
    inputs = example_inputs(
        contribution_yearly_cents=0,
        contribution_change_bps=0,
        interest_bps=0,
        cost_change_bps=0,
        floor_cents=None,
        components=[thing("Roofing", cost, 2029)],
        **option(None, 2029),
    )
    start = example_start(balance_cents=0, bills=None)
    result = (_raised if option is _raise_of else _special)(inputs, start)
    assert result["asked_cents"] == least
    assert result["counted_cents"] == least
    assert result["none"] == (None if least is not None else "out_of_reach")
    if least is not None:
        assert _closing(result, 2029) == 0


def test_no_least() -> None:
    """protects=no amount is given where none does it, and none is asked
    for where none is needed (criterion 8);
    fails_when=a plan that does it already is asked for more than 0, one
    that falls short before the option's year is given an amount, or one
    that the most tried does not help is given that most;
    no_claim=what a board does then.
    """
    # The plan does it already.
    enough = work_out(
        example_inputs(
            cost_change_bps=0,
            raise_dues=_raise_of(None)["raise_dues"],
            special_assessment=_special_of(None)["special_assessment"],
        ),
        example_start(),
    )
    for option in (enough["raise_dues"], enough["special_assessment"]):
        assert option is not None
        assert (option["asked_cents"], option["counted_cents"]) == (0, 0)
        assert (option["worked_out"], option["none"]) == (True, None)
        assert option["years"] == enough["as_it_is"]["years"]
        assert option["parts"] is not None
        assert option["parts"][0]["part_cents"] == 0
    empty: dict[str, Any] = {
        "years": [],
        "lowest": None,
        "answer": None,
        "not_counted": [],
        "asked_cents": None,
        "counted_cents": None,
        "worked_out": True,
        "parts": None,
    }
    # 2030 is below the floor before the first year of either option.
    late = work_out(
        example_inputs(
            raise_dues=_raise_of(None, 2031)["raise_dues"],
            special_assessment=_special_of(None, 2031)["special_assessment"],
        ),
        example_start(),
    )
    assert late["raise_dues"] == {**empty, "none": "too_late"}
    assert late["special_assessment"] == {**empty, "none": "too_late"}
    # In the very year that falls short an option can still do it.
    just = _special(example_inputs(**_special_of(None, 2030)), example_start())
    assert just["none"] is None and just["asked_cents"] is not None
    # A cost no amount tried can pay.
    dear = example_inputs(
        components=[
            thing(f"Thing {n}", 10**12, 2029, cost_year=2026) for n in range(5)
        ],
        raise_dues=_raise_of(None)["raise_dues"],
        special_assessment=_special_of(None)["special_assessment"],
        wait=None,
    )
    beyond = work_out(dear, example_start())
    assert beyond["raise_dues"] == {**empty, "none": "out_of_reach"}
    assert beyond["special_assessment"] == {**empty, "none": "out_of_reach"}


# --- The answer ---------------------------------------------------------------------


def test_a_fund_already_short_covers_nothing_later() -> None:
    """protects=a later balance is not taken for money the fund would have
    (criterion 10);
    fails_when=the thing of 2032 is said to be covered though 2030 ends
    below zero, as the plan is or after a wait;
    no_claim=which work of 2030 was not paid for.
    """
    components = [
        *example_inputs()["components"],
        thing("Gate", 500_000, 2032),
    ]
    inputs = example_inputs(components=components, question=3, **NO_OPTIONS)
    plan = work_out(inputs, example_start())["as_it_is"]
    year = _year(plan, 2032)
    assert year["opening_cents"] == 993_244
    assert year["work_cents"] == 709_260
    assert year["closing_cents"] == 1_742_483
    answer = plan["answer"]
    assert answer is not None
    assert answer["state"] == "not_covered_before"
    assert answer["earlier_below_zero"] == {"year": 2030, "cents": -450_356}

    components[3] = thing("Gate", 500_000, 2031)
    inputs = example_inputs(
        components=components,
        question=3,
        **{**NO_OPTIONS, "wait": {"until_year": 2032, "added_cents": 0}},
    )
    wait = work_out(inputs, example_start())["wait"]
    assert wait is not None and wait["answer"] is not None
    assert wait["answer"]["year"] == 2032
    assert wait["answer"]["state"] == "not_covered_before"
    assert wait["answer"]["earlier_below_zero"] == {"year": 2030, "cents": -450_356}


def _answer(inputs: Inputs, start: Start, key: str = "as_it_is") -> dict[str, Any]:
    plan: dict[str, Any] = dict(work_out(inputs, start))
    answer = plan[key]["answer"]
    assert isinstance(answer, dict)
    return answer


def _money(answer: dict[str, Any]) -> tuple[int, int, int]:
    return answer["dues_cents"], answer["interest_cents"], answer["special_cents"]


def test_what_the_years_money_is() -> None:
    """protects=an answer that needs the year's money can name each kind of
    it that came in and no other (criterion 11);
    fails_when=a special assessment of 0 or of another year gives
    `covered_with_special` or an amount, a rate of 0 gives interest, a year
    with no dues left gives dues, or a raise is not among the dues;
    no_claim=the page's words for them.
    """
    start = example_start()
    answer = _answer(example_inputs(), start)
    assert answer["state"] == "covered_with_dues"
    assert _money(answer) == (1_443_600, 188_475, 0)
    answer = _answer(example_inputs(), start, "raise_dues")
    assert answer["state"] == "covered_with_dues"
    assert _money(answer) == (1_443_600 + 232_320, 195_497, 0)
    answer = _answer(example_inputs(), start, "special_assessment")
    assert answer["state"] == "covered_with_special"
    assert _money(answer) == (1_443_600, 188_475, 936_320)
    # A special assessment of 0, typed, and in another year than the one
    # asked about.
    for option, special in ((_special_of(0), 0), (_special_of(500_000, 2028), 0)):
        answer = _answer(example_inputs(**option), start, "special_assessment")
        assert answer["state"] == "covered_with_dues"
        assert answer["special_cents"] == special
    # One of 0, worked out: nothing more is needed, and still the year's
    # own money is.
    lone = [thing("Roofing", 13_000_000, 2029)]
    answer = _answer(
        example_inputs(cost_change_bps=0, components=lone, **_special_of(None)),
        start,
        "special_assessment",
    )
    assert answer["state"] == "covered_with_dues"
    assert answer["special_cents"] == 0
    # A rate of 0.
    answer = _answer(
        example_inputs(interest_bps=0, cost_change_bps=0, components=lone), start
    )
    assert answer["state"] == "covered_with_dues"
    assert _money(answer) == (1_443_600, 0, 0)
    # The rest of a year billed once in January: the interest alone.
    answer = _answer(
        example_inputs(
            contribution_yearly_cents=4_719_200,
            components=[thing("Roofing", 83_168_300, 2025, cost_year=2025)],
            **NO_OPTIONS,
        ),
        example_start(**REST_OF_2025),
    )
    assert answer["state"] == "covered_with_dues"
    assert _money(answer) == (0, cents("10,396.04"), 0)


def test_the_states_of_a_year_and_of_an_answer() -> None:
    """protects=what a year and an answer say follows from the figures;
    fails_when=a year at the floor is below it, one below zero is only
    below the floor, a year is marked as depending on when the work is paid
    for no work or where it ends below zero, or the years named before and
    after the one asked about are not the first of their kind;
    no_claim=the sentences.
    """
    lone = [thing("Roofing", 1_000, 2028), thing("Gate", 1, 2028)]

    def at(balance: int, **changes: Any) -> Projection:
        plain: dict[str, Any] = {
            **NO_OPTIONS,
            "contribution_yearly_cents": 100,
            "interest_bps": 0,
            "cost_change_bps": 0,
            "components": lone,
            "floor_cents": 500,
        }
        inputs = example_inputs(**{**plain, **changes})
        return work_out(inputs, example_start(balance_cents=balance))["as_it_is"]

    # 2028 opens with the balance and 200, and ends with 901 less.
    for balance, closing, state, timing in (
        (1_201, 500, "ok", False),
        (1_200, 499, "below_floor", False),
        (801, 100, "below_floor", False),
        (800, 99, "below_floor", True),
        (701, 0, "below_floor", True),
        (700, -1, "below_zero", False),
    ):
        year = _year(at(balance), 2028)
        assert (year["closing_cents"], year["state"], year["depends_on_timing"]) == (
            closing,
            state,
            timing,
        )
    # With no floor, zero is not below anything.
    assert _year(at(701, floor_cents=None), 2028)["state"] == "ok"
    result = at(701, floor_cents=None)["answer"]
    assert result is not None
    assert result["below_floor_cents"] is None
    assert result["earlier_below_floor"] is result["later_below_floor"] is None
    assert result["also"] == [1]

    answers = {balance: at(balance)["answer"] for balance in (1_201, 801, 701, 700)}
    assert [answer["state"] for answer in answers.values() if answer] == [
        "covered",
        "covered",
        "covered_with_dues",
        "not_covered",
    ]
    held = answers[701]
    assert held is not None and held["below_floor_cents"] == 500
    assert held["later_below_floor"] == {"year": 2029, "cents": 100}
    assert held["later_below_zero"] is None
    short = answers[700]
    assert short is not None and short["below_floor_cents"] is None
    # A year below zero is below the floor too: both name it.
    owing = at(-150)["answer"]
    assert owing is not None and owing["state"] == "not_covered_before"
    assert owing["earlier_below_zero"] == {"year": 2026, "cents": -50}
    assert owing["earlier_below_floor"] == {"year": 2026, "cents": -50}
    # Of two years that end alike the earlier is the lowest.
    level = at(701, contribution_yearly_cents=0, components=[thing("Gate", 1, 2029)])
    assert level["lowest"] == {"year": 2029, "cents": 700}


def test_the_first_year_can_be_the_lowest() -> None:
    """protects=the lowest year is looked for from the first (criterion 1);
    fails_when=a fund that only grows after its first year is given a later
    year as its lowest, or the first year with another year's closing;
    no_claim=what the first year opens with, which is the start's.
    """
    inputs = example_inputs(
        contribution_yearly_cents=100,
        contribution_change_bps=0,
        interest_bps=0,
        cost_change_bps=0,
        components=[thing("Gate", 1, 2029)],
        **NO_OPTIONS,
    )
    plan = work_out(inputs, example_start(balance_cents=50))["as_it_is"]
    assert [row["closing_cents"] for row in plan["years"][:4]] == [150, 250, 350, 449]
    assert plan["lowest"] == {"year": 2026, "cents": 150}


# --- What is refused ------------------------------------------------------------------


def _refusal(inputs: Inputs, start: Start) -> tuple[str, str | None] | None:
    try:
        check(inputs, start)
    except Refused as refused:
        with pytest.raises(Refused):
            work_out(inputs, start)
        return refused.code, refused.about
    work_out(inputs, start)
    return None


def test_what_is_refused() -> None:
    """protects=a plan is worked out only from numbers that fit one another
    (criterion 19, its rules that need no database);
    fails_when=a rule is missing, is off by one, or names another part of
    the form;
    no_claim=the rules of the month and of the sources.
    """
    start, rest = example_start(), example_start(**REST_OF_2025)
    base = example_inputs()

    def changed(place: int, **changes: Any) -> Inputs:
        components: list[Any] = [*example_inputs()["components"]]
        components[place] = {**components[place], **changes}
        return example_inputs(components=components)

    plain = example_inputs(
        contribution_yearly_cents=4_719_200,
        components=[thing("Roofing", 1, 2026, cost_year=2025)],
        **NO_OPTIONS,
    )
    cases: list[tuple[Inputs, Start, tuple[str, str | None] | None]] = [
        (base, start, None),
        ({**plain, "last_year": 2030}, start, None),
        ({**plain, "last_year": 2029}, start, ("year_out_of_range", None)),
        ({**plain, "last_year": 2055}, start, None),
        ({**plain, "last_year": 2056}, start, ("year_out_of_range", None)),
        # The rest of a year is a row.
        ({**plain, "last_year": 2029}, rest, None),
        ({**plain, "last_year": 2028}, rest, ("year_out_of_range", None)),
        (plain, rest, None),
        (
            {**plain, "contribution_yearly_cents": 4_719_199},
            rest,
            ("contribution_below_billed", None),
        ),
        # With a whole year first, what was billed before it is no matter.
        ({**plain, "contribution_yearly_cents": 0}, start, None),
        (changed(2, due_year=2026), start, None),
        (changed(2, due_year=2025), start, ("component_before_start", "components.2")),
        (changed(1, cost_year=2000), start, None),
        (
            changed(1, cost_year=1999),
            start,
            ("cost_year_out_of_range", "components.1"),
        ),
        (changed(1, cost_year=2026), start, None),
        (
            changed(1, cost_year=2027),
            start,
            ("cost_year_out_of_range", "components.1"),
        ),
        ({**base, "question": 3}, start, ("question_out_of_range", None)),
        (changed(0, due_year=2036), start, ("question_out_of_range", "components.0")),
        (changed(1, due_year=2036), start, None),
        # A raise and a special assessment are for whole years.
        ({**base, **_raise_of(1, 2026)}, start, None),  # type: ignore[typeddict-item]
        ({**plain, **_raise_of(1, 2026)}, rest, None),  # type: ignore[typeddict-item]
        (
            {**plain, **_raise_of(1, 2025)},  # type: ignore[typeddict-item]
            rest,
            ("option_year_out_of_range", "raise_dues"),
        ),
        (
            {**base, **_raise_of(1, 2036)},  # type: ignore[typeddict-item]
            start,
            ("option_year_out_of_range", "raise_dues"),
        ),
        ({**base, **_special_of(1, 2035)}, start, None),  # type: ignore[typeddict-item]
        (
            {**plain, **_special_of(1, 2025)},  # type: ignore[typeddict-item]
            rest,
            ("option_year_out_of_range", "special_assessment"),
        ),
        ({**base, "wait": {"until_year": 2030, "added_cents": 0}}, start, None),
        (
            {**base, "wait": {"until_year": 2029, "added_cents": 0}},
            start,
            ("wait_out_of_range", "wait"),
        ),
        (
            {**base, "wait": {"until_year": 2036, "added_cents": 0}},
            start,
            ("wait_out_of_range", "wait"),
        ),
    ]
    for inputs, from_start, expected in cases:
        assert _refusal(inputs, from_start) == expected, (inputs, expected)


def test_the_order_refusals_are_tried_in() -> None:
    """protects=the command and the reading name the same first fault;
    fails_when=two faults at once give the later one of the spec's table;
    no_claim=the faults of the month, which come before these.
    """
    broken = example_inputs(
        last_year=2020,
        contribution_yearly_cents=0,
        components=[
            thing("Roofing", 1, 2030, cost_year=1990),
            thing("Gate", 1, 2020),
        ],
        question=5,
        raise_dues={"from_year": 1, "yearly_cents": 1},
        special_assessment=_special_of(1, 1)["special_assessment"],
        wait={"until_year": 1, "added_cents": 0},
    )
    start = example_start(**REST_OF_2025)
    mended: list[tuple[str, dict[str, Any]]] = [
        ("year_out_of_range", {"last_year": 2035}),
        ("contribution_below_billed", {"contribution_yearly_cents": 5_000_000}),
        ("component_before_start", {"components": [thing("Roofing", 1, 2030)]}),
        (
            "cost_year_out_of_range",
            {"components": [thing("Roofing", 1, 2030, cost_year=2025)]},
        ),
        ("question_out_of_range", {"question": 0}),
        ("option_year_out_of_range", {"raise_dues": None}),
        ("option_year_out_of_range", {"special_assessment": None}),
        ("wait_out_of_range", {"wait": None}),
    ]
    for code, mend in mended:
        found = _refusal(broken, start)
        assert found is not None and found[0] == code
        broken = {**broken, **mend}  # type: ignore[typeddict-item]
    assert _refusal(broken, start) is None


# --- Any plan at all --------------------------------------------------------------------

RATES = st.integers(0, 2_000)


@st.composite
def _plans(draw: st.DrawFn) -> tuple[Inputs, Start]:
    months_left = draw(st.integers(0, 11))
    first = 2025 if months_left else 2026
    first_whole = first + (1 if months_left else 0)
    last = first + draw(st.integers(4, 29))
    amounts = st.integers(1, 50_000_000)
    components = [
        thing(
            f"Thing {place}",
            draw(amounts),
            draw(st.integers(first, last + (2 if place else 0))),
            cost_year=draw(st.integers(2_000, first)),
            every_years=draw(st.none() | st.integers(1, 10)),
        )
        for place in range(draw(st.integers(1, 4)))
    ]
    due = components[0]["due_year"]
    whole_years = st.integers(first_whole, last)
    option_amount = st.none() | st.integers(0, 50_000_000)
    groups = draw(
        st.dictionaries(st.integers(1, 100_000), st.integers(1, 40), max_size=4)
    )
    billed_already = draw(st.integers(0, 1_000_000))
    start = example_start(
        months_left=months_left,
        balance_cents=draw(st.integers(-10_000_000, 100_000_000)),
        year_billed_cents=billed_already,
        bills_a_year=draw(st.sampled_from([1, 4, 12])),
        **(
            billed(*((homes, cents_) for cents_, homes in sorted(groups.items())))
            if groups
            else {"bills": None}
        ),
    )
    inputs = example_inputs(
        last_year=last,
        floor_cents=draw(st.none() | st.integers(0, 5_000_000)),
        contribution_yearly_cents=billed_already + draw(st.integers(0, 20_000_000)),
        contribution_change_bps=draw(RATES),
        interest_bps=draw(RATES),
        cost_change_bps=draw(RATES),
        components=components,
        question=0,
        raise_dues={
            "from_year": draw(whole_years),
            "yearly_cents": draw(option_amount),
        },
        special_assessment={
            "year": draw(whole_years),
            "amount_cents": draw(option_amount),
            "document_id": None,
            "section_number": None,
        },
        wait=(
            {
                "until_year": draw(st.integers(due + 1, last)),
                "added_cents": draw(st.integers(0, 10_000_000)),
            }
            if due < last
            else None
        ),
    )
    return inputs, start


def _results(plan: Plan) -> list[Projection]:
    every = [
        plan["as_it_is"],
        plan["raise_dues"],
        plan["special_assessment"],
        plan["wait"],
    ]
    return [result for result in every if result is not None]


@settings(max_examples=150, deadline=None)
@given(_plans())
def test_every_year_adds_up(case: tuple[Inputs, Start]) -> None:
    """protects=each column of any plan can be followed by hand (criteria 3,
    4 and 10);
    fails_when=a closing is not its opening with what came in less the
    work, a year does not open with the one before it, a figure is no whole
    number, a second working differs in a byte, or a thing is said to be
    covered where a year up to its own ends below zero;
    no_claim=the numbers typed.
    """
    inputs, start = case
    plan = work_out(inputs, start)
    text = json.dumps(plan)
    # From what a database would hold of it, whatever the order of its keys.
    stored = json.loads(json.dumps(plan, sort_keys=True))
    again = work_out(stored["inputs"], stored["start"])
    assert json.dumps(again, sort_keys=True) == json.dumps(plan, sort_keys=True)
    assert json.dumps(work_out(inputs, start)) == text
    assert "." not in "".join(
        str(value)
        for result in _results(plan)
        for row in result["years"]
        for value in row.values()
        if not isinstance(value, (str, list))
    )
    for result in _results(plan):
        opening = start["balance_cents"]
        for row in result["years"]:
            assert row["opening_cents"] == opening
            assert row["closing_cents"] == (
                opening
                + row["interest_cents"]
                + row["contribution_cents"]
                + row["added_cents"]
                - row["work_cents"]
            )
            assert row["work_cents"] == sum(item["cents"] for item in row["work"])
            assert row["before_dues_cents"] == opening - row["work_cents"]
            assert min(row["interest_cents"], row["contribution_cents"]) >= 0
            opening = row["closing_cents"]
        answer = result["answer"]
        if answer is None:
            continue
        through = [
            row["closing_cents"]
            for row in result["years"]
            if row["year"] <= answer["year"]
        ]
        assert answer["state"].startswith("covered") == (min(through) >= 0)
        if answer["state"] in ("covered_with_dues", "covered_with_special"):
            assert (
                answer["dues_cents"] + answer["interest_cents"]
                + answer["special_cents"] > 0
            )  # fmt: skip


@settings(max_examples=100, deadline=None)
@given(_plans(), st.integers(0, 10**9), st.integers(0, 10**6))
def test_more_money_never_lowers_a_year(
    case: tuple[Inputs, Start], amount: int, more: int
) -> None:
    """protects=the least can be found by halving (criteria 4 and 8);
    fails_when=a larger raise or special assessment lowers any closing, or
    a least that was worked out is not the smallest that does it;
    no_claim=a larger amount is wanted.
    """
    inputs, start = case

    def asking(cents: int | None) -> Plan:
        options: dict[str, Any] = {**inputs}
        options["raise_dues"] = {**options["raise_dues"], "yearly_cents": cents}
        options["special_assessment"] = {
            **options["special_assessment"],
            "amount_cents": cents,
        }
        return work_out(cast(Inputs, options), start)

    def results(asked: int) -> list[Projection]:
        plan = asking(asked)
        assert plan["raise_dues"] is not None
        assert plan["special_assessment"] is not None
        return [plan["raise_dues"], plan["special_assessment"]]

    for less_result, more_result in zip(
        results(amount), results(amount + more), strict=True
    ):
        for low, high in zip(less_result["years"], more_result["years"], strict=True):
            assert high["closing_cents"] >= low["closing_cents"]
    plan = asking(None)
    floor = inputs["floor_cents"]
    for place, option in enumerate((plan["raise_dues"], plan["special_assessment"])):
        assert option is not None
        least = option["asked_cents"]
        if least is None:
            assert not _is_enough(plan["as_it_is"], floor)
            continue
        assert _is_enough(option, floor)
        if least > 0:
            assert not _is_enough(results(least - 1)[place], floor)
