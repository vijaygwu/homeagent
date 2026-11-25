"""The generator's small parts: formats, date offsets, formulas, and the
order in which each kind of thing makes its random draws."""

import random
from typing import Any

import pytest

from world import params
from world.generator import (
    UnitPlan,
    assessment_2026,
    association_key,
    board_title,
    day_string,
    days_in_month,
    draw_dated_pick,
    draw_invoice,
    draw_payment,
    draw_phone,
    draw_service_request,
    draw_sizes,
    draw_unit_plan,
    dump_line,
    email_for,
    event_sort_key,
    invoice_count,
    invoice_number,
    month_start,
    numbered,
    periods,
    person_key,
    pick,
    unit_key,
    unit_label,
    unit_size_full,
    vendor_key,
)


class Scripted(random.Random):
    """A Random whose draws are dictated by the test.

    `randrange` returns the next scripted number, after checking that the
    generator's bounds allow it. `choice` returns the item at the next
    scripted index. Every call is logged, so a test can assert the order.
    """

    def __init__(self, draws: list[int]) -> None:
        super().__init__(0)
        self.draws = list(draws)
        self.calls: list[tuple[Any, ...]] = []

    def randrange(self, start: int, stop: int | None = None, step: int = 1) -> int:
        self.calls.append(("randrange", start, stop))
        value = self.draws.pop(0)
        allowed = range(start) if stop is None else range(start, stop)
        assert value in allowed, f"{value} is outside {allowed}"
        return value

    def choice(self, seq: Any) -> Any:
        assert isinstance(seq, list)
        self.calls.append(("choice", seq))
        return seq[self.draws.pop(0)]


TEXTS = {
    "invoice_pool": ["pool a", "pool b"],
    "invoice_paving": ["paving a", "paving b"],
    "service_request_billing": ["billing a", "billing b"],
    "service_request_other": ["other a", "other b"],
    "violation_pets": ["pets a", "pets b"],
    "arc_solar": ["solar a", "solar b"],
}


# Formats


def test_key_formats() -> None:
    """Keys are zero-padded exactly as the spec writes them."""
    assert association_key(1) == "assoc-001"
    assert association_key(50) == "assoc-050"
    assert unit_label(1) == "0001"
    assert unit_key(1, 1) == "unit-001-0001"
    assert unit_key(50, 399) == "unit-050-0399"
    assert person_key(1) == "person-000001"
    assert person_key(7183) == "person-007183"
    assert vendor_key(1) == "vendor-001"
    assert vendor_key(140) == "vendor-140"


def test_invoice_number_format() -> None:
    """An invoice number is INV-<vendor key>-<five-digit counter>."""
    assert invoice_number("vendor-001", 1) == "INV-vendor-001-00001"
    assert invoice_number("vendor-122", 12345) == "INV-vendor-122-12345"


def test_email_is_the_key_at_example_com() -> None:
    """A person's or vendor's email is its key at example.com."""
    assert email_for("person-000001") == "person-000001@example.com"
    assert email_for("vendor-001") == "vendor-001@example.com"


def test_phone_is_555_01_and_two_drawn_digits() -> None:
    """A phone is 555-01 plus randrange(100) as two digits, zero-padded."""
    low = Scripted([7])
    assert draw_phone(low) == "555-0107"
    assert low.calls == [("randrange", 0, 100)]
    assert draw_phone(Scripted([99])) == "555-0199"
    assert draw_phone(Scripted([0])) == "555-0100"


def test_numbered_appends_from_the_second_use() -> None:
    """A repeated name gets " 2", then " 3"; other names are untouched."""
    seen: dict[str, int] = {}
    names = [numbered(name, seen) for name in ("Ash", "Ash", "Elm", "Ash", "Elm")]
    assert names == ["Ash", "Ash 2", "Elm", "Ash 3", "Elm 2"]


def test_dump_line_is_sorted_compact_ascii_with_one_newline() -> None:
    """JSON is written with sorted keys, no spaces, ASCII escapes, null for
    None, and exactly one trailing newline."""
    line = dump_line({"b": [1, {"d": None, "c": "x y"}], "a": "café"})
    assert line == '{"a":"caf\\u00e9","b":[1,{"c":"x y","d":null}]}\n'
    assert line.isascii()


def test_event_sort_key_compares_seq_as_a_number() -> None:
    """Events sort by date, type, association as strings and then by seq as
    a number, so seq 9 comes before seq 10 and arc before assessment."""

    def event(day: str, kind: str, association: str, seq: int) -> dict[str, Any]:
        return {"date": day, "type": kind, "association": association, "seq": seq}

    in_order = [
        event("2025-01-01", "arc_request_submitted", "assoc-002", 3),
        event("2025-01-01", "assessment_due", "assoc-001", 9),
        event("2025-01-01", "assessment_due", "assoc-001", 10),
        event("2025-01-01", "assessment_due", "assoc-002", 1),
        event("2025-01-01", "payment_received", "assoc-001", 1),
        event("2025-01-02", "arc_request_submitted", "assoc-001", 1),
    ]
    scrambled = [in_order[i] for i in (5, 2, 0, 4, 1, 3)]
    assert sorted(scrambled, key=event_sort_key) == in_order


# Date offsets


def test_day_string_counts_from_2025_01_01() -> None:
    """Offset 0 is 2025-01-01; neither year is a leap year; 729 is the last
    day of 2026."""
    assert day_string(0) == "2025-01-01"
    assert day_string(58) == "2025-02-28"
    assert day_string(59) == "2025-03-01"
    assert day_string(364) == "2025-12-31"
    assert day_string(365) == "2026-01-01"
    assert day_string(729) == "2026-12-31"


def test_month_start_and_length() -> None:
    """Month 0 is January 2025 and month 23 is December 2026."""
    assert month_start(0) == 0
    assert month_start(1) == 31
    assert month_start(12) == 365
    assert month_start(23) == 699
    assert day_string(month_start(23)) == "2026-12-01"
    lengths = [days_in_month(month) for month in range(24)]
    one_year = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    assert lengths == one_year + one_year


def test_periods_monthly() -> None:
    """Monthly billing has 24 periods labelled 2025-01 to 2026-12."""
    monthly = periods("monthly")
    assert len(monthly) == 24
    assert monthly[0] == ("2025-01", 0, 1)
    assert monthly[11] == ("2025-12", 11, 1)
    assert monthly[12] == ("2026-01", 12, 1)
    assert monthly[23] == ("2026-12", 23, 1)


def test_periods_quarterly_and_annual() -> None:
    """Quarterly billing has 8 periods of 3 months starting in January,
    April, July and October; annual billing has 2 periods of 12 months."""
    assert periods("quarterly") == [
        ("2025-Q1", 0, 3),
        ("2025-Q2", 3, 3),
        ("2025-Q3", 6, 3),
        ("2025-Q4", 9, 3),
        ("2026-Q1", 12, 3),
        ("2026-Q2", 15, 3),
        ("2026-Q3", 18, 3),
        ("2026-Q4", 21, 3),
    ]
    assert periods("annual") == [("2025", 0, 12), ("2026", 12, 12)]


# Formulas


def test_unit_size_full_runs_from_20_to_399() -> None:
    """Size is 20 + (380 * r**4) // 10**24: 20 at r = 0, 399 at the largest
    r, and skewed toward small associations."""
    assert unit_size_full(0) == 20
    assert unit_size_full(999_999) == 399
    assert unit_size_full(500_000) == 20 + 23
    assert unit_size_full(900_000) == 20 + 249
    sizes = [unit_size_full(r) for r in range(0, 1_000_000, 1_000)]
    assert sizes == sorted(sizes)


def test_invoice_count_formula() -> None:
    """Invoices per month are min(60, max(10, 8 + (units + 4) // 8))."""
    assert invoice_count(20) == 11
    assert invoice_count(100) == 21
    assert invoice_count(399) == 58
    # The floor and the ceiling.
    assert invoice_count(1) == 10
    assert invoice_count(11) == 10
    assert invoice_count(12) == 10
    assert invoice_count(20 - 1) == 10
    assert invoice_count(411) == 59
    assert invoice_count(412) == 60
    assert invoice_count(5_000) == 60
    # (units + 4) // 8 steps up at 4 below each multiple of 8.
    assert invoice_count(27) == 11
    assert invoice_count(28) == 12


def test_assessment_2026_rounds_half_up() -> None:
    """2026 is the 2025 amount times (100 + percent) / 100, rounded half up
    to a whole cent."""
    assert assessment_2026(32_500, 4) == 33_800
    assert assessment_2026(32_500, 0) == 32_500
    assert assessment_2026(34_700, 5) == 36_435
    assert assessment_2026(15_050, 1) == 15_201
    assert assessment_2026(15_049, 1) == 15_199


def test_pick_reads_a_percent_table() -> None:
    """A draw takes the first row whose bound is above it; each bound itself
    belongs to the next row."""
    assert [pick(d, params.CHANNELS) for d in (0, 49, 50, 79, 80, 99)] == [
        "email",
        "email",
        "portal",
        "portal",
        "phone",
        "phone",
    ]
    assert [
        pick(d, params.SERVICE_CATEGORIES) for d in (0, 39, 40, 64, 65, 79, 80, 89, 90)
    ] == [
        "maintenance",
        "maintenance",
        "billing",
        "billing",
        "rules",
        "rules",
        "amenity",
        "amenity",
        "other",
    ]
    assert [pick(d, params.PAYMENT_METHODS) for d in (0, 54, 55, 84, 85, 99)] == [
        "ach",
        "ach",
        "check",
        "check",
        "card",
        "card",
    ]
    with pytest.raises(ValueError):
        pick(100, params.CHANNELS)


def test_board_titles_in_seating_order() -> None:
    """Seats are president, treasurer, secretary, vice president, and then
    directors."""
    assert [board_title(position) for position in range(7)] == [
        "president",
        "treasurer",
        "secretary",
        "vice_president",
        "director",
        "director",
        "director",
    ]


# Draw order


def test_sizes_small_scale_draw_once_each() -> None:
    """A small-scale size is 50 + randrange(101), one draw per association."""
    rng = Scripted([0, 100, 37])
    assert draw_sizes(rng, "small", 3) == [50, 150, 87]
    assert rng.calls == [("randrange", 101, None)] * 3


def test_sizes_full_scale_redraw_together_until_the_total_fits() -> None:
    """At full scale all sizes are drawn again, as a set, until their total
    is from 4,800 through 5,200."""
    too_small = [0] * 50
    too_large = [999_999] * 50
    # 30 associations of 20 units and 20 of 210 units: exactly 4,800.
    lowest_total = [0] * 30 + [840_897] * 20
    assert unit_size_full(840_897) == 210
    rng = Scripted(too_small + too_large + lowest_total)
    sizes = draw_sizes(rng, "full", 50)
    assert sizes == [20] * 30 + [210] * 20
    assert sum(sizes) == 4_800
    assert rng.calls == [("randrange", 1_000_000, None)] * 150
    assert rng.draws == []


def test_sizes_full_scale_accept_the_highest_total() -> None:
    """A total of exactly 5,200 is accepted, and 5,201 is not."""
    # 30 of 20 units, 19 of 230 units and one of 231 units: 5,201.
    over = [0] * 30 + [862_202] * 19 + [863_227]
    assert unit_size_full(862_202) == 230
    assert unit_size_full(863_227) == 231
    # 30 of 20 units and 20 of 230 units: exactly 5,200.
    highest_total = [0] * 30 + [862_202] * 20
    rng = Scripted(over + highest_total)
    assert sum(draw_sizes(rng, "full", 50)) == 5_200
    assert len(rng.calls) == 100


def test_unit_plan_one_owner_living_in() -> None:
    """Draws under 80, any, under 85: one new owner who lives in the unit.
    The reuse draw is made even though the association has no owner yet."""
    rng = Scripted([79, 0, 84])
    assert draw_unit_plan(rng, []) == UnitPlan(owners=1, reused_owner=None, tenants=0)
    assert rng.calls == [("randrange", 100, None)] * 3


def test_unit_plan_two_owners_reuse_and_tenants() -> None:
    """Draws, in order: owners, reuse, the reused owner, owner-occupied,
    tenant count. 80 means two owners, 2 means reuse, 85 means rented."""
    owners = ["person-000001", "person-000002", "person-000003"]
    rng = Scripted([80, 2, 1, 85, 3])
    assert draw_unit_plan(rng, owners) == UnitPlan(
        owners=2, reused_owner="person-000002", tenants=3
    )
    assert rng.calls == [
        ("randrange", 100, None),
        ("randrange", 100, None),
        ("choice", owners),
        ("randrange", 100, None),
        ("randrange", 1, 4),
    ]


def test_unit_plan_reuse_boundary() -> None:
    """A reuse draw of 3 does not reuse, and draws no owner."""
    rng = Scripted([0, 3, 0])
    plan = draw_unit_plan(rng, ["person-000001"])
    assert plan == UnitPlan(owners=1, reused_owner=None, tenants=0)
    assert rng.calls == [("randrange", 100, None)] * 3


def test_unit_plan_tenant_counts() -> None:
    """A rented unit has 1 to 3 tenants."""
    assert draw_unit_plan(Scripted([0, 50, 99, 1]), []).tenants == 1
    assert draw_unit_plan(Scripted([0, 50, 99, 3]), []).tenants == 3
    with pytest.raises(AssertionError):
        draw_unit_plan(Scripted([0, 50, 99, 4]), [])


def test_payment_early_is_clamped_to_the_first_day() -> None:
    """p under 88 pays 0 to 10 days before the due day, never before day 0.
    Draws, in order: p, days, method."""
    rng = Scripted([87, 10, 54])
    assert draw_payment(rng, 5) == (0, "ach")
    assert rng.calls == [
        ("randrange", 100, None),
        ("randrange", 0, 11),
        ("randrange", 100, None),
    ]
    assert draw_payment(Scripted([0, 0, 0]), 31) == (31, "ach")
    assert draw_payment(Scripted([0, 10, 55]), 31) == (21, "check")


def test_payment_late_and_very_late() -> None:
    """p 88 to 94 pays 1 to 30 days late; p 95 to 97 pays 31 to 120 days
    late."""
    late = Scripted([88, 1, 84])
    assert draw_payment(late, 100) == (101, "check")
    assert late.calls[1] == ("randrange", 1, 31)
    assert draw_payment(Scripted([94, 30, 85]), 100) == (130, "card")
    very_late = Scripted([95, 31, 99])
    assert draw_payment(very_late, 100) == (131, "card")
    assert very_late.calls[1] == ("randrange", 31, 121)
    assert draw_payment(Scripted([97, 120, 0]), 100) == (220, "ach")


def test_no_payment_draws_nothing_more() -> None:
    """p of 98 or 99 means no payment, and no draw follows it."""
    for p in (98, 99):
        rng = Scripted([p])
        assert draw_payment(rng, 100) is None
        assert rng.calls == [("randrange", 100, None)]


def test_payment_after_the_last_day_is_dropped_after_its_draws() -> None:
    """A payment on 2026-12-31 is kept. One a day later is dropped, but
    only after its method draw, so later draws do not move."""
    december_first = 699
    assert draw_payment(Scripted([88, 30, 0]), december_first) == (729, "ach")
    dropped = Scripted([95, 31, 0])
    assert draw_payment(dropped, december_first) is None
    assert len(dropped.calls) == 3
    assert dropped.draws == []


def test_invoice_draw_order_routine_trade() -> None:
    """Draws, in order: day, the 1-in-40 draw, trade, amount, vendor,
    description. A non-zero second draw picks among the routine trades."""
    major = ["roofing", "painting", "paving"]
    routine = ["landscaping", "pool", "plumbing"]
    vendors = {"pool": ["vendor-006", "vendor-007"], "paving": ["vendor-040"]}
    rng = Scripted([27, 1, 1, 30_000, 1, 0])
    # Month 1 is February 2025: 28 days, starting on day 31.
    invoice = draw_invoice(rng, 1, major, routine, vendors, TEXTS)
    assert invoice == (31 + 27, "pool", 30_000, "vendor-007", "pool a")
    assert rng.calls == [
        ("randrange", 28, None),
        ("randrange", 40, None),
        ("choice", routine),
        ("randrange", 30_000, 600_001),
        ("choice", vendors["pool"]),
        ("choice", TEXTS["invoice_pool"]),
    ]


def test_invoice_draw_major_trade_and_highest_amount() -> None:
    """A second draw of 0 picks among roofing, painting and paving, and the
    highest amount of a range can be drawn."""
    major = ["roofing", "painting", "paving"]
    routine = ["landscaping", "pool", "plumbing"]
    vendors = {"pool": ["vendor-006"], "paving": ["vendor-040", "vendor-041"]}
    rng = Scripted([0, 0, 2, 9_000_000, 0, 1])
    invoice = draw_invoice(rng, 0, major, routine, vendors, TEXTS)
    assert invoice == (0, "paving", 9_000_000, "vendor-040", "paving b")
    assert rng.calls[0] == ("randrange", 31, None)
    assert rng.calls[2] == ("choice", major)
    assert rng.calls[3] == ("randrange", 200_000, 9_000_001)


def test_service_request_draw_order_with_a_unit() -> None:
    """Draws, in order: day, the no-unit draw, unit, channel, category,
    text."""
    units = ["unit-001-0001", "unit-001-0002"]
    rng = Scripted([13, 1, 1, 50, 40, 1])
    request = draw_service_request(rng, 0, units, TEXTS)
    assert request == (13, "unit-001-0002", "portal", "billing", "billing b")
    assert rng.calls == [
        ("randrange", 31, None),
        ("randrange", 5, None),
        ("choice", units),
        ("randrange", 100, None),
        ("randrange", 100, None),
        ("choice", TEXTS["service_request_billing"]),
    ]


def test_service_request_without_a_unit_draws_no_unit() -> None:
    """A no-unit draw of 0 leaves the unit empty and skips the unit draw."""
    rng = Scripted([30, 0, 99, 99, 0])
    # Month 23 is December 2026: 31 days, starting on day 699.
    request = draw_service_request(rng, 23, ["unit-001-0001"], TEXTS)
    assert request == (729, None, "phone", "other", "other a")
    assert [call[0] for call in rng.calls] == [
        "randrange",
        "randrange",
        "randrange",
        "randrange",
        "choice",
    ]


def test_violation_and_arc_draw_order() -> None:
    """Draws, in order: a day offset over all 730 days, unit, the category
    or project type, text."""
    units = ["unit-001-0001", "unit-001-0002"]
    categories = ["landscaping", "trash", "parking", "exterior", "pets", "noise"]
    rng = Scripted([729, 1, 4, 0])
    violation = draw_dated_pick(rng, units, categories, "violation", TEXTS)
    assert violation == (729, "unit-001-0002", "pets", "pets a")
    assert rng.calls == [
        ("randrange", 730, None),
        ("choice", units),
        ("choice", categories),
        ("choice", TEXTS["violation_pets"]),
    ]
    project_types = ["paint", "fence", "roof", "solar", "landscaping", "addition"]
    request = draw_dated_pick(
        Scripted([0, 0, 3, 1]), units, project_types, "arc", TEXTS
    )
    assert request == (0, "unit-001-0001", "solar", "solar b")
