"""The arithmetic of a reserve plan, and its only place
(docs/specs/f1-reserve-fund-planner.md, "The arithmetic").

It reads no database and no clock and imports nothing of Django. It takes
what a person typed (`Inputs`) and what the books held on the last day of a
closed month (`Start`), both in the form a plan stores them in, and returns
the whole plan in that form. So a stored plan can be worked out again from
what it holds, and must come out the same.

Every amount is a whole number of cents. Every amount worked out is rounded
once, by `divided`, and one that grows over several years is worked out from
the amount typed and never from a rounded one.

A year goes in one order: interest on what it opens with, then what comes
in, then the work.

A change to what this file works out is a new `content_version`.
"""

from collections.abc import Callable
from typing import Literal, NamedTuple, TypedDict

MONTHS_IN_YEAR = 12
# A rate is in hundredths of a percent: this many are the whole.
WHOLE_BPS = 10_000
MIN_ROWS = 5
MAX_ROWS = 30
FIRST_COST_YEAR = 2000
# The most that is tried for "the least that does it".
MOST_TRIED_CENTS = 10**12


# --- What goes in, as it is stored ----------------------------------------------


class Component(TypedDict):
    name: str
    cost_cents: int
    # The year whose dollars the cost is in.
    cost_year: int
    due_year: int
    every_years: int | None
    document_id: str | None
    section_number: str | None
    source_gives_cost_year: bool | None


class RaiseDues(TypedDict):
    from_year: int
    # Null for the least that does it.
    yearly_cents: int | None


class SpecialAssessment(TypedDict):
    year: int
    # Null for the least that does it.
    amount_cents: int | None
    document_id: str | None
    section_number: str | None


class Wait(TypedDict):
    until_year: int
    added_cents: int


class Inputs(TypedDict):
    last_year: int
    floor_cents: int | None
    contribution_yearly_cents: int
    contribution_change_bps: int
    interest_bps: int
    cost_change_bps: int
    components: list[Component]
    question: int
    raise_dues: RaiseDues | None
    special_assessment: SpecialAssessment | None
    wait: Wait | None


class Bill(TypedDict):
    """The homes billed alike for the latest bill."""

    homes: int
    assessment_cents: int
    reserve_cents: int


class Start(TypedDict):
    period: str
    as_of: str
    months_left: int
    cash_cents: int
    owed_by_operating_cents: int
    owed_to_vendors_cents: int
    balance_cents: int
    year_first_month: str
    year_billed_cents: int
    year_interest_cents: int
    year_spent_cents: int
    homes: int
    latest_bill: str | None
    bills_a_year: int | None
    bills: list[Bill] | None


# --- What comes out, as it is stored --------------------------------------------


class YearRow(TypedDict):
    year: int
    first_month: str
    last_month: str
    months: int


class YearCents(TypedDict):
    year: int
    cents: int


class Work(TypedDict):
    component: int
    cents: int


YearState = Literal["ok", "below_floor", "below_zero"]
AnswerState = Literal[
    "not_covered_before",
    "not_covered",
    "covered",
    "covered_with_special",
    "covered_with_dues",
]
NoLeast = Literal["too_late", "out_of_reach"]


class ProjectedYear(YearRow):
    opening_cents: int
    interest_cents: int
    contribution_cents: int
    added_cents: int
    work: list[Work]
    work_cents: int
    closing_cents: int
    before_dues_cents: int
    state: YearState
    depends_on_timing: bool


class Answer(TypedDict):
    component: int
    year: int
    state: AnswerState
    opening_cents: int
    work_cents: int
    closing_cents: int
    dues_cents: int
    interest_cents: int
    special_cents: int
    below_floor_cents: int | None
    earlier_below_zero: YearCents | None
    earlier_below_floor: YearCents | None
    later_below_zero: YearCents | None
    later_below_floor: YearCents | None
    also: list[int]


class Part(TypedDict):
    homes: int
    assessment_cents: int
    part_cents: int
    through_last_year_cents: int


class Projection(TypedDict):
    years: list[ProjectedYear]
    lowest: YearCents | None
    answer: Answer | None
    not_counted: list[int]


class Charge(Projection):
    asked_cents: int | None
    counted_cents: int | None
    worked_out: bool
    none: NoLeast | None
    parts: list[Part] | None


class Waiting(Projection):
    cost_before_cents: int
    cost_after_cents: int
    more_cents: int
    by_cost_change_cents: int
    by_waiting_cents: int


class Plan(TypedDict):
    inputs: Inputs
    start: Start
    as_it_is: Projection
    raise_dues: Charge | None
    special_assessment: Charge | None
    wait: Waiting | None


# --- Refusals -------------------------------------------------------------------


class Refused(Exception):
    """The plan cannot be worked out. `about` names the part of the form it
    is about, or is None."""

    def __init__(self, code: str, about: str | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.about = about


def check(inputs: Inputs, start: Start) -> None:
    """Raise `Refused` for the first rule the inputs break, in the order the
    spec tries them. The rules here need the inputs and the start alone."""
    first = first_row(start)
    last_year = inputs["last_year"]
    components = inputs["components"]
    if not MIN_ROWS <= last_year - first["year"] + 1 <= MAX_ROWS:
        raise Refused("year_out_of_range")
    if first_contribution(inputs, start) < 0:
        raise Refused("contribution_below_billed")
    for place, component in enumerate(components):
        if component["due_year"] < first["year"]:
            raise Refused("component_before_start", f"components.{place}")
    for place, component in enumerate(components):
        if not FIRST_COST_YEAR <= component["cost_year"] <= first["year"]:
            raise Refused("cost_year_out_of_range", f"components.{place}")
    question = inputs["question"]
    if not 0 <= question < len(components):
        raise Refused("question_out_of_range")
    asked_about = components[question]
    if asked_about["due_year"] > last_year:
        raise Refused("question_out_of_range", f"components.{question}")
    # A raise and a special assessment are for a whole year: the rest of a
    # year is not one.
    first_whole = first["year"] + (0 if first["months"] == MONTHS_IN_YEAR else 1)
    raised, special = inputs["raise_dues"], inputs["special_assessment"]
    if raised is not None and not first_whole <= raised["from_year"] <= last_year:
        raise Refused("option_year_out_of_range", "raise_dues")
    if special is not None and not first_whole <= special["year"] <= last_year:
        raise Refused("option_year_out_of_range", "special_assessment")
    wait = inputs["wait"]
    if wait is not None and not (
        asked_about["due_year"] < wait["until_year"] <= last_year
    ):
        raise Refused("wait_out_of_range", "wait")


# --- Whole cents ----------------------------------------------------------------


def divided(amount: int, by: int) -> int:
    """`amount / by` to the nearest whole number, a half going up: the one
    rule of rounding."""
    return (2 * amount + by) // (2 * by)


def grown(amount: int, bps: int, years: int) -> int:
    """`amount` after `years` years of a yearly change of `bps`, rounded
    once."""
    return divided(amount * (WHOLE_BPS + bps) ** years, WHOLE_BPS**years)


# --- The years ------------------------------------------------------------------


def month_number(month: str) -> int:
    """A month written YYYY-MM, as a count of months."""
    return int(month[:4]) * MONTHS_IN_YEAR + int(month[5:7]) - 1


def month_label(number: int) -> str:
    return f"{number // MONTHS_IN_YEAR:04d}-{number % MONTHS_IN_YEAR + 1:02d}"


def first_row(start: Start) -> YearRow:
    """The rest of the fiscal year the closed month is in, or the next
    fiscal year where nothing of it is left. A fiscal year is named by the
    calendar year it starts in."""
    year_start = month_number(start["year_first_month"])
    months = start["months_left"]
    if months == 0:
        year_start += MONTHS_IN_YEAR
        months = MONTHS_IN_YEAR
    last = year_start + MONTHS_IN_YEAR - 1
    return {
        "year": year_start // MONTHS_IN_YEAR,
        "first_month": month_label(last - months + 1),
        "last_month": month_label(last),
        "months": months,
    }


def year_rows(start: Start, count: int) -> list[YearRow]:
    """The first `count` years of a plan from this start. Every year after
    the first is twelve months."""
    first = first_row(start)
    rows = [first]
    last = month_number(first["last_month"])
    for after in range(1, count):
        year_end = last + after * MONTHS_IN_YEAR
        rows.append(
            {
                "year": first["year"] + after,
                "first_month": month_label(year_end - MONTHS_IN_YEAR + 1),
                "last_month": month_label(year_end),
                "months": MONTHS_IN_YEAR,
            }
        )
    return rows


def first_contribution(inputs: Inputs, start: Start) -> int:
    """What still comes in during the first year. For the rest of a year it
    is the whole year's less what the books hold as billed in it already;
    below zero where more was billed than was typed."""
    typed = inputs["contribution_yearly_cents"]
    return typed if start["months_left"] == 0 else typed - start["year_billed_cents"]


# --- One projection -------------------------------------------------------------


class _Basis(NamedTuple):
    """What a year holds before an option adds any money to it."""

    row: YearRow
    contribution_cents: int
    work: list[Work]


def _rounds(component: Component, last_year: int) -> range:
    """The years a thing is done in, through `last_year`."""
    every = component["every_years"]
    due = component["due_year"]
    if every is None:
        return range(due, min(due, last_year) + 1)
    return range(due, last_year + 1, every)


def _cost(component: Component, bps: int, year: int) -> int:
    return grown(component["cost_cents"], bps, year - component["cost_year"])


def _basis(inputs: Inputs, start: Start, *, waited: Wait | None) -> list[_Basis]:
    """Each year's contribution and work. With `waited` the thing the
    question is about moves to its new year, its later rounds with it, and
    what waiting adds is counted in that year alone."""
    last_year = inputs["last_year"]
    rows = year_rows(start, last_year - first_row(start)["year"] + 1)
    work: dict[int, list[Work]] = {row["year"]: [] for row in rows}
    for place, component in enumerate(inputs["components"]):
        moved = component
        waits = waited if place == inputs["question"] else None
        if waits is not None:
            moved = {**component, "due_year": waits["until_year"]}
        for year in _rounds(moved, last_year):
            cents = _cost(moved, inputs["cost_change_bps"], year)
            if waits is not None and year == waits["until_year"]:
                cents += waits["added_cents"]
            work[year].append({"component": place, "cents": cents})
    typed, change = (
        inputs["contribution_yearly_cents"],
        inputs["contribution_change_bps"],
    )
    return [
        _Basis(
            row,
            first_contribution(inputs, start)
            if after == 0
            else grown(typed, change, after),
            work[row["year"]],
        )
        for after, row in enumerate(rows)
    ]


def _years(
    inputs: Inputs, start: Start, basis: list[_Basis], added: dict[int, int]
) -> list[ProjectedYear]:
    """The years one after another. `added` is what an option adds, by
    year."""
    floor = inputs["floor_cents"]
    opening = start["balance_cents"]
    years: list[ProjectedYear] = []
    for row, contribution, work in basis:
        interest = 0
        if opening > 0:
            interest = divided(
                opening * inputs["interest_bps"] * row["months"],
                WHOLE_BPS * MONTHS_IN_YEAR,
            )
        more = added.get(row["year"], 0)
        work_cents = sum(item["cents"] for item in work)
        closing = opening + interest + contribution + more - work_cents
        before_dues = opening - work_cents
        state: YearState = "ok"
        if closing < 0:
            state = "below_zero"
        elif floor is not None and closing < floor:
            state = "below_floor"
        years.append(
            {
                **row,
                "opening_cents": opening,
                "interest_cents": interest,
                "contribution_cents": contribution,
                "added_cents": more,
                "work": work,
                "work_cents": work_cents,
                "closing_cents": closing,
                "before_dues_cents": before_dues,
                "state": state,
                "depends_on_timing": bool(work) and before_dues < 0 <= closing,
            }
        )
        opening = closing
    return years


def _first_below(years: list[ProjectedYear], least: int | None) -> YearCents | None:
    """The first of these years that ends below `least`."""
    if least is None:
        return None
    for year in years:
        if year["closing_cents"] < least:
            return {"year": year["year"], "cents": year["closing_cents"]}
    return None


def _answer(
    inputs: Inputs, years: list[ProjectedYear], asked_year: int, *, special: bool
) -> Answer:
    """What the plan says of the thing the question is about, in the first
    year it is done. `special` says that the money an option adds is a
    special assessment, and not a raise of the dues."""
    question, floor = inputs["question"], inputs["floor_cents"]
    at = next(i for i, year in enumerate(years) if year["year"] == asked_year)
    year, earlier, later = years[at], years[:at], years[at + 1 :]
    closing = year["closing_cents"]
    special_cents = year["added_cents"] if special else 0
    earlier_below_zero = _first_below(earlier, 0)
    state: AnswerState
    if earlier_below_zero is not None:
        # A fund that was already short has not paid for something, so what
        # it shows later is not money it would have.
        state = "not_covered_before"
    elif closing < 0:
        state = "not_covered"
    elif year["before_dues_cents"] >= 0:
        state = "covered"
    elif special_cents > 0:
        state = "covered_with_special"
    else:
        state = "covered_with_dues"
    return {
        "component": question,
        "year": asked_year,
        "state": state,
        "opening_cents": year["opening_cents"],
        "work_cents": year["work_cents"],
        "closing_cents": closing,
        "dues_cents": year["contribution_cents"] + year["added_cents"] - special_cents,
        "interest_cents": year["interest_cents"],
        "special_cents": special_cents,
        "below_floor_cents": (
            floor - closing if floor is not None and 0 <= closing < floor else None
        ),
        "earlier_below_zero": earlier_below_zero,
        "earlier_below_floor": _first_below(earlier, floor),
        "later_below_zero": _first_below(later, 0),
        "later_below_floor": _first_below(later, floor),
        "also": [
            item["component"] for item in year["work"] if item["component"] != question
        ],
    }


def _not_counted(inputs: Inputs) -> list[int]:
    return [
        place
        for place, component in enumerate(inputs["components"])
        if component["due_year"] > inputs["last_year"]
    ]


def _projection(
    inputs: Inputs,
    years: list[ProjectedYear],
    asked_year: int,
    *,
    special: bool = False,
) -> Projection:
    # `min` keeps the first of two alike, which is the earlier year.
    lowest = min(years, key=lambda year: year["closing_cents"])
    return {
        "years": years,
        "lowest": {"year": lowest["year"], "cents": lowest["closing_cents"]},
        "answer": _answer(inputs, years, asked_year, special=special),
        "not_counted": _not_counted(inputs),
    }


# --- What a home pays -----------------------------------------------------------


class _Group(NamedTuple):
    """The homes whose latest regular assessment was the same."""

    homes: int
    assessment_cents: int


def _groups(start: Start) -> list[_Group] | None:
    """The homes by what each was billed, the least first, or None where no
    part can be worked out."""
    bills = start["bills"]
    if bills is None:
        return None
    homes: dict[int, int] = {}
    for bill in bills:
        billed = bill["assessment_cents"]
        homes[billed] = homes.get(billed, 0) + bill["homes"]
    return [_Group(count, billed) for billed, count in sorted(homes.items())]


class _Shares(NamedTuple):
    """How an amount is divided. For a raise, `bills` is how many bills a
    year has and the amount grows by `bps` a year; for a special assessment
    there is one bill and no growth."""

    groups: list[_Group] | None
    # What all the homes were billed together; 0 where there are no groups.
    whole: int
    bills: int
    bps: int

    def part(self, amount: int, group: _Group, after: int) -> int:
        """One bill of one home, `after` years after the first: worked out
        from the whole amount and rounded once, at the end."""
        return divided(
            amount * group.assessment_cents * (WHOLE_BPS + self.bps) ** after,
            self.whole * self.bills * WHOLE_BPS**after,
        )

    def counted(self, amount: int, after: int) -> int:
        """What the parts of a year add up to, which is what would be
        billed. Where no part can be worked out it is the amount itself."""
        if self.groups is None:
            return grown(amount, self.bps, after)
        return self.bills * sum(
            group.homes * self.part(amount, group, after) for group in self.groups
        )

    def parts(self, amount: int, years: int) -> list[Part] | None:
        """Each group's part, and what one home of it has paid after
        `years` years."""
        if self.groups is None:
            return None
        return [
            {
                "homes": group.homes,
                "assessment_cents": group.assessment_cents,
                "part_cents": self.part(amount, group, 0),
                "through_last_year_cents": self.bills
                * sum(self.part(amount, group, after) for after in range(years)),
            }
            for group in self.groups
        ]


def _shares(start: Start, bills: int, bps: int) -> _Shares:
    groups = _groups(start)
    whole = sum(group.homes * group.assessment_cents for group in groups or [])
    return _Shares(groups, whole, bills, bps)


# --- The options ----------------------------------------------------------------


def _least(does: Callable[[int], bool]) -> int | None:
    """The smallest amount that does it, or None where the most that is
    tried does not. A larger amount never lowers a year, so it is found by
    halving."""
    if not does(MOST_TRIED_CENTS):
        return None
    low, high = 0, MOST_TRIED_CENTS
    while low < high:
        middle = (low + high) // 2
        if does(middle):
            high = middle
        else:
            low = middle + 1
    return low


def _charge(
    inputs: Inputs,
    start: Start,
    basis: list[_Basis],
    *,
    shares: _Shares,
    # The years the money comes in, the first of them first.
    in_years: range,
    typed_cents: int | None,
    special: bool,
) -> Charge:
    """A raise or a special assessment: the plan as it is, with the money
    the option brings in."""

    def years_with(amount: int) -> list[ProjectedYear]:
        added = {
            year: shares.counted(amount, after) for after, year in enumerate(in_years)
        }
        return _years(inputs, start, basis, added)

    least_allowed = inputs["floor_cents"] or 0

    def does(amount: int) -> bool:
        return _first_below(years_with(amount), least_allowed) is None

    asked = typed_cents
    none: NoLeast | None = None
    if asked is None:
        short = _first_below(_years(inputs, start, basis, {}), least_allowed)
        if short is None:
            asked = 0
        elif short["year"] < in_years[0]:
            none = "too_late"
        else:
            asked = _least(does)
            if asked is None:
                none = "out_of_reach"
    if asked is None:
        return {
            "years": [],
            "lowest": None,
            "answer": None,
            "not_counted": _not_counted(inputs),
            "asked_cents": None,
            "counted_cents": None,
            "worked_out": True,
            "none": none,
            "parts": None,
        }
    asked_year = inputs["components"][inputs["question"]]["due_year"]
    return {
        **_projection(inputs, years_with(asked), asked_year, special=special),
        "asked_cents": asked,
        "counted_cents": shares.counted(asked, 0),
        "worked_out": typed_cents is None,
        "none": None,
        "parts": shares.parts(asked, len(in_years)),
    }


def _raise_dues(
    inputs: Inputs, start: Start, basis: list[_Basis], option: RaiseDues
) -> Charge:
    return _charge(
        inputs,
        start,
        basis,
        shares=_shares(
            start, start["bills_a_year"] or 1, inputs["contribution_change_bps"]
        ),
        in_years=range(option["from_year"], inputs["last_year"] + 1),
        typed_cents=option["yearly_cents"],
        special=False,
    )


def _special_assessment(
    inputs: Inputs, start: Start, basis: list[_Basis], option: SpecialAssessment
) -> Charge:
    return _charge(
        inputs,
        start,
        basis,
        shares=_shares(start, 1, 0),
        in_years=range(option["year"], option["year"] + 1),
        typed_cents=option["amount_cents"],
        special=True,
    )


def _wait(inputs: Inputs, start: Start, option: Wait) -> Waiting:
    component = inputs["components"][inputs["question"]]
    until, added = option["until_year"], option["added_cents"]
    before = _cost(component, inputs["cost_change_bps"], component["due_year"])
    later = _cost(component, inputs["cost_change_bps"], until)
    basis = _basis(inputs, start, waited=option)
    return {
        **_projection(inputs, _years(inputs, start, basis, {}), until),
        "cost_before_cents": before,
        "cost_after_cents": later + added,
        "more_cents": later + added - before,
        "by_cost_change_cents": later - before,
        "by_waiting_cents": added,
    }


# --- The plan -------------------------------------------------------------------


def work_out(inputs: Inputs, start: Start) -> Plan:
    """The whole plan. The inputs must have passed `check`: it is called
    here again, so that nothing is ever worked out from inputs it refuses."""
    check(inputs, start)
    basis = _basis(inputs, start, waited=None)
    asked_year = inputs["components"][inputs["question"]]["due_year"]
    raised, special, wait = (
        inputs["raise_dues"],
        inputs["special_assessment"],
        inputs["wait"],
    )
    return {
        "inputs": inputs,
        "start": start,
        "as_it_is": _projection(inputs, _years(inputs, start, basis, {}), asked_year),
        "raise_dues": (
            None if raised is None else _raise_dues(inputs, start, basis, raised)
        ),
        "special_assessment": (
            None
            if special is None
            else _special_assessment(inputs, start, basis, special)
        ),
        "wait": None if wait is None else _wait(inputs, start, wait),
    }
