"""The world's money (M1 child 1): each association's reserve share, spend
percent and opening cash, invoices scaled to what the association bills,
and proof that nothing else in the world moved.

Every check on a generated world recomputes from world.json and
events.jsonl with arithmetic written out in this file. None of them calls
the generator's formulas, and the numbers they use are the spec's, written
out here and not read from params.py.
"""

import ast
import hashlib
import json
import random
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from world import documents, generator, params, vendor_records
from world.generator import (
    EVENTS_FILE,
    WORLD_FILE,
    MoneyPlan,
    draw_money_plan,
    generate,
    invoice_amounts,
    invoice_fund,
    month_budget,
    opening_operating_cash,
    opening_reserve_cash,
    reserve_share,
)
from world.tests.conftest import Written
from world.tests.test_generator_units import Scripted

Json = dict[str, Any]

# The five fields this child adds to every association.
MONEY_KEYS = (
    "reserve_cents_2025",
    "reserve_cents_2026",
    "operating_spend_percent",
    "opening_operating_cash_cents",
    "opening_reserve_cash_cents",
)
# The three fields it adds to events, and the type that carries each.
NEW_EVENT_FIELDS = {
    "reserve_cents": "assessment_due",
    "fund": "vendor_invoice_received",
    "weight": "vendor_invoice_received",
}
# SHA-256 of world.json and of events.jsonl for seed 1, as the generator
# wrote them before this child (main at 827a8f2), by scale.
BEFORE_MONEY = {
    "full": (
        "14ee5c4b39cc33c44d2df5702ef1c78fdd29536fe1be54ce1a3c40caca27c42b",
        "0c6317aed113b6713272a9d004dbbb0728c60dc0634999ae8be7a8cfdb34ea97",
    ),
    "small": (
        "f7d4289624791edda39d4ce9ee3832c1f7f8e3296a52dfcc802f125cd845f80c",
        "07e0f454aa1fc07e2d5aca9c3ebd541b2b91cdd66f67af5bfad6b6b96f70cca3",
    ),
}
# What M1 child 5, the world's bank, added later: two fields on every
# association and five event types. The two comparisons with the files from
# before this child take them out first, and then do what they always did.
BANK_KEYS = ("operating_bank_fee_cents", "reserve_interest_bps")
BANK_EVENT_TYPES = (
    "vendor_bill_approved",
    "vendor_payment_issued",
    "reserve_transfer",
    "bank_transaction",
    "bank_statement",
)
# Events by type for seed 1 at full scale. The first six are as they were
# before this child and after it; the last five came with the bank.
FULL_EVENT_COUNTS = {
    "assessment_due": 89_198,
    "payment_received": 87_217,
    "vendor_invoice_received": 24_480,
    "service_request": 7_200,
    "violation_observed": 650,
    "arc_request_submitted": 500,
    "vendor_bill_approved": 24_387,
    "vendor_payment_issued": 23_939,
    "reserve_transfer": 930,
    "bank_transaction": 52_210,
    "bank_statement": 2_400,
}
RESERVE_TRADES = ("roofing", "painting", "paving")
# Lowest and highest weight by trade, both included.
WEIGHT_RANGE = {
    "landscaping": (30_000, 600_000),
    "pool": (30_000, 600_000),
    "janitorial": (30_000, 600_000),
    "pest_control": (30_000, 600_000),
    "plumbing": (15_000, 450_000),
    "electrical": (15_000, 450_000),
    "hvac": (15_000, 450_000),
    "general_handyman": (15_000, 450_000),
    "tree_service": (15_000, 450_000),
    "roofing": (200_000, 9_000_000),
    "painting": (200_000, 9_000_000),
    "paving": (200_000, 9_000_000),
}
MONTHS_IN_PERIOD = {"monthly": 1, "quarterly": 3, "annual": 12}


@pytest.fixture(params=["full", "small"])
def written(
    request: pytest.FixtureRequest, full_world: Written, small_world: Written
) -> Written:
    """Seed 1 at full scale, then at small scale."""
    return full_world if request.param == "full" else small_world


# Reading the two files


def _canonical(value: Any) -> bytes:
    """`value` in the form the generator writes: sorted keys, compact
    separators, ASCII, one trailing newline."""
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return text.encode("ascii") + b"\n"


def _whole_cents(value: Any) -> bool:
    """Whether `value` is an integer, and not a float or a boolean."""
    return type(value) is int


def _month(day: str) -> int:
    """How many months after January 2025 the date `day` falls in."""
    return (int(day[:4]) - 2025) * 12 + int(day[5:7]) - 1


def _of_type(events: list[Json], kind: str) -> list[Json]:
    return [event for event in events if event["type"] == kind]


@dataclass(frozen=True)
class Month:
    """One association's month: what it may be invoiced, by the spec's
    formulas, and the invoices dated in it."""

    association: Json
    # Counted from 0, which is January 2025.
    month: int
    target: int
    reserve_income: int
    invoices: list[Json]


def _months(world: Json, events: list[Json]) -> list[Month]:
    """Every association's 24 months: associations in file order, months
    ascending. A month with no invoice is listed with none."""
    units_in = Counter(unit["association"] for unit in world["units"])
    dated: dict[tuple[str, int], list[Json]] = {}
    for invoice in _of_type(events, "vendor_invoice_received"):
        key = (invoice["association"], _month(invoice["date"]))
        dated.setdefault(key, []).append(invoice)
    months = []
    for association in world["associations"]:
        units = units_in[association["key"]]
        for month in range(24):
            year = 2025 + month // 12
            reserve = association[f"reserve_cents_{year}"]
            assessment = association[f"assessment_cents_{year}"]
            operating_income = units * (assessment - reserve)
            reserve_income = units * reserve
            target = operating_income * association["operating_spend_percent"] // 100
            months.append(
                Month(
                    association=association,
                    month=month,
                    target=target,
                    reserve_income=reserve_income,
                    invoices=dated.get((association["key"], month), []),
                )
            )
    return months


# The checks, shared by the seed 1 tests and the any-seed test


def _assert_association_money(world: Json) -> None:
    """L1-3: the five fields of every association are what the test's own
    copy of the second stream and the four formulas give."""
    keys = [association["key"] for association in world["associations"]]
    assert keys == sorted(keys)
    units_in = Counter(unit["association"] for unit in world["units"])
    money = random.Random(world["seed"] + 1_000_003)
    for association in world["associations"]:
        r = money.randrange(10, 31)
        s = money.randrange(82, 98)
        mo = money.randrange(2, 4)
        mr = money.randrange(12, 61)
        units = units_in[association["key"]]
        a25 = association["assessment_cents_2025"]
        a26 = association["assessment_cents_2026"]
        reserve_cents_2025 = (a25 * r + 50) // 100
        expected = {
            "reserve_cents_2025": reserve_cents_2025,
            "reserve_cents_2026": (a26 * r + 50) // 100,
            "operating_spend_percent": s,
            "opening_operating_cash_cents": units * (a25 - reserve_cents_2025) * mo,
            "opening_reserve_cash_cents": units * reserve_cents_2025 * mr,
        }
        found = {key: association[key] for key in MONEY_KEYS}
        assert found == expected, association["key"]
        assert all(_whole_cents(value) for value in found.values())


def _assert_invoice_amounts(world: Json, events: list[Json]) -> None:
    """L1-3a: every invoice's amount is the one the formulas give from the
    weights of its association's month. The fund is taken from the trade
    here, not from the invoice's `fund`."""
    checked = 0
    for month in _months(world, events):
        total_weight = sum(
            invoice["weight"]
            for invoice in month.invoices
            if invoice["trade"] not in RESERVE_TRADES
        )
        reserve_weight = sum(
            invoice["weight"]
            for invoice in month.invoices
            if invoice["trade"] in RESERVE_TRADES
        )
        for invoice in month.invoices:
            weight = invoice["weight"]
            if invoice["trade"] in RESERVE_TRADES:
                divisor = max(reserve_weight, 9_000_000)
                expected = weight * month.reserve_income // divisor
            else:
                expected = weight * month.target // total_weight
            assert invoice["amount_cents"] == expected, invoice
            checked += 1
    assert checked == len(_of_type(events, "vendor_invoice_received"))


def _assert_operating_fits(world: Json, events: list[Json]) -> None:
    """L1-4 and L1-5: a month's operating invoices add up to the target or
    to less than one cent per invoice below it, and a year's add up to less
    than the operating share of that year's assessments."""
    units_in = Counter(unit["association"] for unit in world["units"])
    invoiced: Counter[tuple[str, int]] = Counter()
    for month in _months(world, events):
        operating = [
            invoice["amount_cents"]
            for invoice in month.invoices
            if invoice["fund"] == "operating"
        ]
        if operating:
            assert month.target - len(operating) < sum(operating) <= month.target
        year = 2025 + month.month // 12
        invoiced[(month.association["key"], year)] += sum(operating)

    # The operating share billed in each calendar year, from the events.
    billed: Counter[tuple[str, int]] = Counter()
    for event in _of_type(events, "assessment_due"):
        year = int(event["due_date"][:4])
        billed[(event["association"], year)] += (
            event["amount_cents"] - event["reserve_cents"]
        )
    for association in world["associations"]:
        key = association["key"]
        for year in (2025, 2026):
            # Every unit and every month, whatever the billing frequency.
            operating_share = (
                association[f"assessment_cents_{year}"]
                - association[f"reserve_cents_{year}"]
            )
            assert billed[(key, year)] == units_in[key] * 12 * operating_share
            assert invoiced[(key, year)] < billed[(key, year)], (key, year)


def _assert_reserve_stays_positive(world: Json, events: list[Json]) -> None:
    """L1-6: a month's reserve invoices add up to at most that month's
    reserve income, and at every month end the opening reserve cash plus
    the reserve share of every assessment due so far, less every reserve
    invoice dated so far, is above zero."""
    billed: Counter[tuple[str, int]] = Counter()
    for event in _of_type(events, "assessment_due"):
        key = (event["association"], _month(event["due_date"]))
        billed[key] += event["reserve_cents"]
    net = 0
    for month in _months(world, events):
        key = month.association["key"]
        if month.month == 0:
            net = month.association["opening_reserve_cash_cents"]
        reserve = sum(
            invoice["amount_cents"]
            for invoice in month.invoices
            if invoice["fund"] == "reserve"
        )
        assert reserve <= month.reserve_income, (key, month.month)
        net += billed[(key, month.month)] - reserve
        assert net > 0, (key, month.month)


def _assert_amounts_above_zero(events: list[Json]) -> None:
    """L1-7: every invoice amount is a whole number of cents above zero."""
    for invoice in _of_type(events, "vendor_invoice_received"):
        assert _whole_cents(invoice["amount_cents"]), invoice
        assert invoice["amount_cents"] > 0, invoice


def _assert_new_event_fields(world: Json, events: list[Json]) -> None:
    """L1-8: an assessment's reserve share is its association's monthly
    share times the months in the period, above zero and below the amount;
    an invoice's fund is `reserve` exactly for roofing, painting and paving,
    and its weight is inside its trade's range. No other event carries any
    of the three new fields."""
    association = {a["key"]: a for a in world["associations"]}
    for event in events:
        for field, kind in NEW_EVENT_FIELDS.items():
            assert (field in event) == (event["type"] == kind), event
        if event["type"] == "assessment_due":
            of = association[event["association"]]
            months = MONTHS_IN_PERIOD[of["assessment_frequency"]]
            monthly = of[f"reserve_cents_{event['period'][:4]}"]
            assert _whole_cents(event["reserve_cents"]), event
            assert event["reserve_cents"] == monthly * months, event
            assert 0 < event["reserve_cents"] < event["amount_cents"], event
        elif event["type"] == "vendor_invoice_received":
            in_reserve = event["trade"] in RESERVE_TRADES
            assert event["fund"] == ("reserve" if in_reserve else "operating"), event
            lowest, highest = WEIGHT_RANGE[event["trade"]]
            assert _whole_cents(event["weight"]), event
            assert lowest <= event["weight"] <= highest, event


# Seed 1 at full and small scale: nothing but money moved (L1-1, L1-2)


def test_entities_unchanged_by_money(written: Written) -> None:
    """protects=every entity of the world is as it was before this child;
    fails_when=`world.json` without the five new keys hashes differently
    from the recorded value, at either scale;
    no_claim=seed 1 only.
    """
    world = json.loads((written.folder / WORLD_FILE).read_bytes())
    for association in world["associations"]:
        for key in BANK_KEYS:
            del association[key]
        for key in MONEY_KEYS:
            del association[key]
    digest = hashlib.sha256(_canonical(world)).hexdigest()
    assert digest == BEFORE_MONEY[world["scale"]][0]


def test_events_unchanged_by_money(written: Written) -> None:
    """protects=every event is as it was, apart from the three new fields
    and invoice amounts;
    fails_when=the normalized event file is not byte-identical to the file
    generated before this child, at either scale, or an event count changes;
    no_claim=seed 1 only.
    """
    lines = (written.folder / EVENTS_FILE).read_bytes().split(b"\n")
    # The file ends with a newline, so the last piece is empty.
    assert lines.pop() == b""
    digest = hashlib.sha256()
    # Every line of the file is counted, the bank's five types included.
    counts = Counter(json.loads(line)["type"] for line in lines)
    for line in lines:
        event = json.loads(line)
        if event["type"] in BANK_EVENT_TYPES:
            # Added after this child: not part of the file it is compared with.
            continue
        event.pop("reserve_cents", None)
        event.pop("fund", None)
        if event["type"] == "vendor_invoice_received":
            # The weight is the number that used to be the amount.
            event["amount_cents"] = event.pop("weight")
        digest.update(_canonical(event))
    scale = written.world["scale"]
    assert digest.hexdigest() == BEFORE_MONEY[scale][1]
    if scale == "full":
        assert counts == FULL_EVENT_COUNTS


# Seed 1 at full and small scale: the money rules (L1-3 to L1-8)


def test_invoice_amounts_follow_the_formulas(written: Written) -> None:
    """protects=each invoice is its weight's share of the month's target,
    in both funds;
    fails_when=any invoice's amount differs from the amount recomputed from
    the weights in the file;
    no_claim=the weights themselves are checked against today's file by the
    test above, for seed 1 only.
    """
    _assert_invoice_amounts(written.world, written.events)


def test_association_money_fields_follow_the_draws(written: Written) -> None:
    """protects=each association's reserve share, spend percent and opening
    cash are what the second stream and the formulas give;
    fails_when=any of the five fields differs from the value the test
    derives from its own copy of the stream;
    no_claim=seed 1, both scales; the test repeats the draw order, so a
    change of order in both places would agree.
    """
    assert written.world["seed"] == 1
    _assert_association_money(written.world)


def test_operating_invoices_fit_income(written: Written) -> None:
    """protects=no association is invoiced more for operations than it
    bills;
    fails_when=a month's operating invoices exceed the target, or a year's
    exceed the year's operating assessments;
    no_claim=says nothing about cash received, only amounts billed.
    """
    _assert_operating_fits(written.world, written.events)


def test_reserve_net_assets_stay_positive(written: Written) -> None:
    """protects=the reserve fund is never invoiced for more than it is
    worth;
    fails_when=a month's reserve invoices exceed that month's reserve
    income, or at some month end the opening reserve plus contributions
    billed is not above reserve invoices;
    no_claim=counts contributions when billed, not when paid, so it says
    nothing about cash in the reserve bank account.
    """
    _assert_reserve_stays_positive(written.world, written.events)


def test_every_invoice_amount_is_above_zero(written: Written) -> None:
    """Every invoice of seed 1, at both scales, is for a whole number of
    cents above zero (L1-7)."""
    _assert_amounts_above_zero(written.events)


def test_new_event_fields_follow_their_rules(written: Written) -> None:
    """For seed 1 at both scales, every assessment carries its period's
    reserve share, every invoice the fund of its trade and a weight inside
    the trade's range, and no other event carries a new field (L1-8)."""
    _assert_new_event_fields(written.world, written.events)


def test_seed_1_reaches_both_reserve_divisors(full_world: Written) -> None:
    """Seed 1 at full scale has months whose reserve weights add up to more
    than 9,000,000 and months where they do not, and an association billed
    at each frequency with reserve invoices, so the tests above meet both
    branches of the reserve formula."""
    above = below = 0
    frequencies = set()
    for month in _months(full_world.world, full_world.events):
        weights = [i["weight"] for i in month.invoices if i["fund"] == "reserve"]
        if not weights:
            continue
        frequencies.add(month.association["assessment_frequency"])
        if sum(weights) > 9_000_000:
            above += 1
        else:
            below += 1
    assert above > 0 and below > 0
    assert sorted(frequencies) == ["annual", "monthly", "quarterly"]


# Any seed


@settings(max_examples=20, deadline=None)
@given(seed=st.integers(min_value=0, max_value=2**32 - 1))
def test_money_rules_hold_for_any_seed(seed: int) -> None:
    """For 20 random seeds at small scale: the association fields follow the
    draws, every invoice follows the formulas, operating invoices fit
    income, reserve net assets stay above zero, every amount is above zero,
    and the new event fields follow their rules (L1-3 to L1-8)."""
    world, events = generate(seed, "small")
    _assert_association_money(world)
    _assert_invoice_amounts(world, events)
    _assert_operating_fits(world, events)
    _assert_reserve_stays_positive(world, events)
    _assert_amounts_above_zero(events)
    _assert_new_event_fields(world, events)


# The parameters


def test_money_parameters_are_the_specified_ones() -> None:
    """The six money parameters are the spec's numbers, the divisor is the
    highest weight a reserve invoice can draw, and the reserve trades are
    the generator's major trades."""
    assert params.MONEY_SEED_OFFSET == 1_000_003
    assert params.RESERVE_PERCENT_RANGE == (10, 31)
    assert params.OPERATING_SPEND_PERCENT_RANGE == (82, 98)
    assert params.OPENING_OPERATING_MONTHS_RANGE == (2, 4)
    assert params.OPENING_RESERVE_MONTHS_RANGE == (12, 61)
    assert params.RESERVE_INVOICE_DIVISOR == 9_000_000
    assert params.RESERVE_INVOICE_DIVISOR == max(
        params.INVOICE_CENTS[trade][1] for trade in RESERVE_TRADES
    )
    assert params.MAJOR_TRADES == RESERVE_TRADES
    assert params.INVOICE_CENTS == WEIGHT_RANGE


# Integer arithmetic only

# What a `/` in generator.py may have on its left: the three places a path
# is joined. Any other `/` is a division that gives a float.
PATH_JOINS = ("Path(__file__).parent", "TEMPLATE_DIR", "out_dir")


def float_faults(source: str, path_joins: tuple[str, ...] = ()) -> list[str]:
    """Each place `source` leaves whole numbers: a `/` that is not one of
    the path joins, a `/=`, a float literal, a call to float or round, or
    an import of math. `path_joins` names further path joins, allowed for
    the one module the call is about and for no other."""
    faults = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            if ast.unparse(node.left) not in (*PATH_JOINS, *path_joins):
                faults.append(f"divides: {ast.unparse(node)}")
        elif isinstance(node, ast.AugAssign) and isinstance(node.op, ast.Div):
            faults.append(f"divides: {ast.unparse(node)}")
        elif isinstance(node, ast.Constant) and isinstance(node.value, float):
            faults.append(f"float literal: {node.value}")
        elif isinstance(node, ast.Call) and ast.unparse(node.func) in (
            "float",
            "round",
        ):
            faults.append(f"calls {ast.unparse(node.func)}")
        elif isinstance(node, ast.Import):
            faults += [f"imports {a.name}" for a in node.names if a.name == "math"]
        elif isinstance(node, ast.ImportFrom) and node.module == "math":
            faults.append("imports math")
    return faults


@pytest.mark.parametrize("module", [generator, params])
def test_generator_arithmetic_is_whole_numbers(module: Any) -> None:
    """Neither generator.py nor params.py divides with `/`, writes a float
    literal, calls float or round, or imports math, so every amount is
    worked out in whole numbers on every machine."""
    assert float_faults(Path(module.__file__).read_text()) == []


# What a `/` in documents.py may have on its left besides the joins above:
# the folder of its own templates, built in two steps, and the folder it
# reads world.json from and writes its two files into.
DOCUMENTS_PATH_JOINS = (
    "Path(__file__).parent / 'templates'",
    "DOCUMENT_TEMPLATE_DIR",
    "folder",
)


def test_documents_arithmetic_is_whole_numbers() -> None:
    """world/documents.py divides with `/` nowhere but in its own path
    joins, writes no number with a point, calls neither float nor round and
    does not import math (D1-8). Its joins are allowed for it alone: the
    list the generator and the parameters are checked against is as it was."""
    source = Path(documents.__file__).read_text()
    assert float_faults(source, DOCUMENTS_PATH_JOINS) == []
    # The module does join paths in each of those ways, so the argument is
    # needed, and without it the same source is reported.
    assert len(float_faults(source)) >= len(DOCUMENTS_PATH_JOINS)
    assert float_faults("path = folder / name\n") != []
    assert float_faults("path = folder / name\n", ("folder",)) == []
    assert float_faults("cents = folder / 2.5\n", ("folder",)) != []
    assert PATH_JOINS == ("Path(__file__).parent", "TEMPLATE_DIR", "out_dir")


def test_vendor_records_arithmetic_is_whole_numbers() -> None:
    """protects=the vendor records are worked out in whole numbers on every
    machine (V2-5);
    fails_when=world/vendor_records.py divides with `/` anywhere but where
    it joins the folder it reads world.json from and writes its one file
    into, writes a number with a point, calls float or round, or imports
    math;
    no_claim=its join is allowed for it alone: the list the generator and
    the parameters are checked against is as it was.
    """
    source = Path(vendor_records.__file__).read_text()
    assert float_faults(source, ("folder",)) == []
    # The module does join paths so, and without the argument the same
    # source is reported.
    assert len(float_faults(source)) >= 2
    assert "//" in source
    assert PATH_JOINS == ("Path(__file__).parent", "TEMPLATE_DIR", "out_dir")


@pytest.mark.parametrize(
    "line",
    [
        "cents = weight * target / total",
        "cents = int(weight * target / total)",
        "cents /= 2",
        "share = 0.25",
        "share = 1e-2",
        "cents = float(weight)",
        "cents = round(weight * share)",
        "import math",
        "from math import floor",
    ],
)
def test_float_check_sees_each_form(line: str) -> None:
    """The check behind test_generator_arithmetic_is_whole_numbers reports
    every way of leaving whole numbers that it names."""
    assert float_faults(f"import json\n{line}\n") != []


def test_float_check_passes_what_the_generator_needs() -> None:
    """Floor division, whole-number literals and the path joins are not
    reported."""
    source = (
        "from pathlib import Path\n"
        'TEMPLATE_DIR = Path(__file__).parent / "templates"\n'
        'path = TEMPLATE_DIR / f"{name}.txt"\n'
        "cents = (weight * 9_000_000 + 50) // 100\n"
    )
    assert float_faults(source) == []


# The formulas, one at a time


def test_reserve_share_of_a_whole_dollar_assessment() -> None:
    """The 2025 reserve share is the percent of a whole-dollar assessment,
    which is always a whole number of cents."""
    assert reserve_share(34_700, 25) == 8_675
    assert reserve_share(15_000, 10) == 1_500
    assert reserve_share(65_000, 30) == 19_500


def test_reserve_share_rounds_half_up() -> None:
    """The 2026 reserve share is rounded half up to a cent: 3,643.5 becomes
    3,644 and 3,643.4 becomes 3,643."""
    assert reserve_share(36_435, 25) == 9_109
    assert reserve_share(36_435, 10) == 3_644
    assert reserve_share(36_434, 10) == 3_643
    assert reserve_share(36_435, 30) == 10_931


def test_opening_operating_cash_is_months_of_operating_income() -> None:
    """Opening operating cash is units times the 2025 assessment less its
    reserve share, times the months drawn."""
    assert opening_operating_cash(272, 34_700, 8_675, 2) == 14_157_600
    assert opening_operating_cash(20, 15_000, 4_500, 3) == 630_000


def test_opening_reserve_cash_is_months_of_reserve_income() -> None:
    """Opening reserve cash is units times the 2025 reserve share times the
    months drawn."""
    assert opening_reserve_cash(272, 8_675, 34) == 80_226_400
    assert opening_reserve_cash(20, 1_500, 12) == 360_000


def test_operating_invoices_share_the_target() -> None:
    """Weights 1, 2 and 3 against a target of 100 give 16, 33 and 50: each
    is its weight's share, rounded down, whatever the reserve income."""
    month = [("operating", 1), ("operating", 2), ("operating", 3)]
    assert invoice_amounts(month, 100, 1_000) == [16, 33, 50]
    assert invoice_amounts(month, 100, 0) == [16, 33, 50]


def test_reserve_invoices_share_one_month_of_reserve_income() -> None:
    """One reserve invoice is weight * income // 9,000,000: the highest
    weight takes the whole month's reserve income and the lowest 2/90 of
    it. Two of the highest weight take half each, and the operating target
    plays no part."""
    assert invoice_amounts([("reserve", 9_000_000)], 100, 1_000) == [1_000]
    assert invoice_amounts([("reserve", 200_000)], 100, 1_000) == [22]
    assert invoice_amounts([("reserve", 200_000)], 0, 9_000) == [200]
    two = [("reserve", 9_000_000), ("reserve", 9_000_000)]
    assert invoice_amounts(two, 100, 1_000) == [500, 500]
    # Each fund is scaled against its own weights only, in the order given.
    mixed = [("operating", 1), ("reserve", 9_000_000), ("operating", 3)]
    assert invoice_amounts(mixed, 100, 1_000) == [25, 1_000, 75]


def test_a_month_without_operating_invoices_scales_none() -> None:
    """A month with only reserve invoices, or with no invoice at all,
    divides by no operating weight, and a month with no reserve invoice
    scales only its operating ones."""
    assert invoice_amounts([("reserve", 4_500_000)], 100, 1_000) == [500]
    assert invoice_amounts([], 100, 1_000) == []
    assert invoice_amounts([("operating", 7)], 100, 1_000) == [100]


def test_month_budget_is_target_and_reserve_income() -> None:
    """The operating target is the spend percent of units times the
    operating share, rounded down, and the reserve income is units times
    the reserve share, each from the year's own figures."""
    association = {
        "assessment_cents_2025": 34_700,
        "assessment_cents_2026": 36_435,
        "reserve_cents_2025": 8_675,
        "reserve_cents_2026": 9_109,
        "operating_spend_percent": 87,
    }
    # 272 * 26,025 = 7,078,800, and 87% of it is 6,158,556.
    assert month_budget(association, 272, 2025) == (6_158_556, 2_359_600)
    # 272 * 27,326 = 7,432,672, and 87% of it is 6,466,424.64.
    assert month_budget(association, 272, 2026) == (6_466_424, 2_477_648)


def test_invoice_fund_by_trade() -> None:
    """Roofing, painting and paving are paid from the reserve fund and the
    other nine trades from the operating fund."""
    funds = {trade: invoice_fund(trade) for trade in params.TRADES}
    assert funds == {
        "landscaping": "operating",
        "pool": "operating",
        "roofing": "reserve",
        "plumbing": "operating",
        "electrical": "operating",
        "hvac": "operating",
        "painting": "reserve",
        "paving": "reserve",
        "pest_control": "operating",
        "janitorial": "operating",
        "tree_service": "operating",
        "general_handyman": "operating",
    }


def test_money_plan_draw_order() -> None:
    """Draws, in order: reserve percent from 10 to 30, operating spend
    percent from 82 to 97, opening operating months 2 or 3, opening reserve
    months from 12 to 60, and nothing else."""
    money = Scripted([30, 82, 3, 12])
    assert draw_money_plan(money) == MoneyPlan(
        reserve_percent=30,
        operating_spend_percent=82,
        opening_operating_months=3,
        opening_reserve_months=12,
    )
    assert money.calls == [
        ("randrange", 10, 31),
        ("randrange", 82, 98),
        ("randrange", 2, 4),
        ("randrange", 12, 61),
    ]
    assert money.draws == []
