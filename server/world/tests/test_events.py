"""The event stream: its volumes and order (C3-5), and the rules each event
type follows."""

import re
from collections import Counter
from datetime import date, timedelta
from itertools import pairwise
from typing import Any

import pytest

from world import params
from world.generator import load_templates
from world.tests.conftest import Written

EVENT_KEYS = {
    "assessment_due": {
        "association",
        "unit",
        "due_date",
        "period",
        "amount_cents",
        "reserve_cents",
    },
    "payment_received": {
        "association",
        "unit",
        "amount_cents",
        "method",
        "applies_to_period",
    },
    "vendor_invoice_received": {
        "association",
        "vendor",
        "invoice_number",
        "trade",
        "fund",
        "weight",
        "amount_cents",
        "description",
    },
    "service_request": {"association", "unit", "channel", "category", "text"},
    "violation_observed": {"association", "unit", "category", "note"},
    "arc_request_submitted": {"association", "unit", "project_type", "description"},
    "vendor_bill_approved": {
        "association",
        "vendor",
        "invoice_number",
        "approved_by",
    },
    "vendor_payment_issued": {
        "association",
        "vendor",
        "invoice_number",
        "account",
        "amount_cents",
        "method",
        "check_number",
        "reference",
        "paid_by",
    },
    "reserve_transfer": {"association", "amount_cents", "made_by"},
    "bank_transaction": {
        "association",
        "account",
        "kind",
        "direction",
        "amount_cents",
        "reference",
        "description",
    },
    "bank_statement": {
        "association",
        "account",
        "period",
        "opening_balance_cents",
        "closing_balance_cents",
        "line_count",
    },
}
# The five types M1 child 5 added: paying vendors, and the bank. None of
# them names a unit.
BANK_EVENT_TYPES = (
    "vendor_bill_approved",
    "vendor_payment_issued",
    "reserve_transfer",
    "bank_transaction",
    "bank_statement",
)
PERIODS_IN_24_MONTHS = {"monthly": 24, "quarterly": 8, "annual": 2}
MONTHS_IN_PERIOD = {"monthly": 1, "quarterly": 3, "annual": 12}
PERIOD_LABEL = {
    "monthly": r"202[56]-(0[1-9]|1[0-2])",
    "quarterly": r"202[56]-Q[1-4]",
    "annual": r"202[56]",
}
INVOICE_CENTS = {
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


def _of_type(written: Written, kind: str) -> list[dict[str, Any]]:
    """The events of one type, in seq order: the order they were made in."""
    events = [event for event in written.events if event["type"] == kind]
    return sorted(events, key=lambda event: event["seq"])


def _units_in(world: dict[str, Any]) -> Counter[str]:
    return Counter(unit["association"] for unit in world["units"])


def _share(part: int, whole: int, low: int, high: int) -> bool:
    """Whether part / whole is from low through high, both per thousand."""
    return low * whole <= 1_000 * part <= high * whole


# C3-5


def test_event_counts_full(full_world: Written) -> None:
    """protects=the event stream has the specified volumes and order;
    fails_when=any count in C3-5 is off, a date is out of range, or lines are
    out of order;
    no_claim=seed 1 only; does not check amounts against a ledger.
    """
    world, events = full_world.world, full_world.events
    counts = Counter(event["type"] for event in events)
    assert sorted(counts) == sorted(EVENT_KEYS)

    # Recomputed from world.json and params.py.
    units_in = _units_in(world)
    assessments = sum(
        units_in[a["key"]]
        * (params.MONTHS // params.PERIOD_MONTHS[a["assessment_frequency"]])
        for a in world["associations"]
    )
    invoices = sum(
        params.MONTHS
        * min(
            params.INVOICE_COUNT_MAX,
            max(
                params.INVOICE_COUNT_MIN,
                params.INVOICE_COUNT_BASE
                + (units_in[a["key"]] + params.INVOICE_COUNT_UNITS_ADDED)
                // params.INVOICE_COUNT_UNITS_PER,
            ),
        )
        for a in world["associations"]
    )
    assert counts["assessment_due"] == assessments
    assert counts["vendor_invoice_received"] == invoices

    assert counts["service_request"] == 7_200
    assert counts["violation_observed"] == 650
    assert counts["arc_request_submitted"] == 500

    # The bank's five types, as docs/specs/m1-5-world-bank.md gives them.
    assert counts["vendor_bill_approved"] == 24_387
    assert counts["vendor_payment_issued"] == 23_939
    assert counts["reserve_transfer"] == 930
    assert counts["bank_transaction"] == 52_210
    assert counts["bank_statement"] == 2_400

    # The share of assessments with no payment event is 1.5% to 4.0%.
    assessed = {
        (event["unit"], event["period"]): True
        for event in events
        if event["type"] == "assessment_due"
    }
    paid = {
        (event["unit"], event["applies_to_period"]): True
        for event in events
        if event["type"] == "payment_received"
    }
    assert len(assessed) == counts["assessment_due"]
    assert len(paid) == counts["payment_received"]
    assert all(key in assessed for key in paid)
    assert _share(len(assessed) - len(paid), len(assessed), 15, 40)

    # Every date is from 2025-01-01 through 2026-12-31.
    for event in events:
        assert (
            date(2025, 1, 1) <= date.fromisoformat(event["date"]) <= date(2026, 12, 31)
        )
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", event["date"])

    # Lines are sorted by date, type, association key as strings, then seq as
    # a number, and no two lines share all four.
    keys = [(e["date"], e["type"], e["association"], e["seq"]) for e in events]
    assert all(isinstance(key[3], int) for key in keys)
    assert all(earlier < later for earlier, later in pairwise(keys))


def test_parameters_recomputed_against_are_the_specified_ones() -> None:
    """The parameters test_event_counts_full recomputes with are the spec's
    numbers, so the recomputation cannot drift along with the generator."""
    assert params.MONTHS == 24
    assert params.PERIOD_MONTHS == MONTHS_IN_PERIOD
    assert (
        params.INVOICE_COUNT_BASE,
        params.INVOICE_COUNT_UNITS_ADDED,
        params.INVOICE_COUNT_UNITS_PER,
        params.INVOICE_COUNT_MIN,
        params.INVOICE_COUNT_MAX,
    ) == (8, 4, 8, 10, 60)
    assert params.INVOICE_CENTS == INVOICE_CENTS


# Fields and seq


def test_every_event_has_its_type_s_fields(full_world: Written) -> None:
    """Each line has type, date, seq and exactly the fields the spec lists
    for its type; seq counts each type from 1 with no gap."""
    seqs: dict[str, list[int]] = {kind: [] for kind in EVENT_KEYS}
    for event in full_world.events:
        assert set(event) == EVENT_KEYS[event["type"]] | {"type", "date", "seq"}
        seqs[event["type"]].append(event["seq"])
    for kind, numbers in seqs.items():
        assert sorted(numbers) == list(range(1, len(numbers) + 1)), kind


def test_events_name_units_of_their_own_association(full_world: Written) -> None:
    """Every event's association exists, and its unit is one of that
    association's units. Only a service request may have no unit."""
    world = full_world.world
    association_keys = [a["key"] for a in world["associations"]]
    association_of = {u["key"]: u["association"] for u in world["units"]}
    for event in full_world.events:
        if "unit" not in event:
            assert event["type"] in ("vendor_invoice_received", *BANK_EVENT_TYPES)
            assert event["association"] in association_keys
        elif event["unit"] is None:
            assert event["type"] == "service_request"
            assert event["association"] in association_keys
        else:
            assert association_of[event["unit"]] == event["association"]


def test_events_are_made_in_the_walk_order(full_world: Written) -> None:
    """In seq order, each type walks associations in key order; assessments
    and payments then walk periods ascending and units in key order;
    invoices and service requests walk months ascending."""
    due: dict[tuple[str, str], str] = {}
    assessments = _of_type(full_world, "assessment_due")
    for event in assessments:
        due[(event["unit"], event["period"])] = event["due_date"]
    walked = [(e["association"], e["due_date"], e["unit"]) for e in assessments]
    assert walked == sorted(walked)

    payments = _of_type(full_world, "payment_received")
    walked = [
        (e["association"], due[(e["unit"], e["applies_to_period"])], e["unit"])
        for e in payments
    ]
    assert walked == sorted(walked)

    for kind in ("vendor_invoice_received", "service_request"):
        by_month = [
            (e["association"], e["date"][:7]) for e in _of_type(full_world, kind)
        ]
        assert by_month == sorted(by_month), kind
    for kind in ("violation_observed", "arc_request_submitted"):
        by_association = [e["association"] for e in _of_type(full_world, kind)]
        assert by_association == sorted(by_association), kind


# Assessments and payments


def test_assessments_cover_every_unit_and_period(full_world: Written) -> None:
    """Each unit has one assessment per period of its association's
    frequency, due on the period's first day, labelled 2025-01, 2025-Q1 or
    2025, for the year's monthly amount times the months in the period."""
    world = full_world.world
    association = {a["key"]: a for a in world["associations"]}
    assessments = _of_type(full_world, "assessment_due")
    per_unit = Counter(event["unit"] for event in assessments)
    for unit in world["units"]:
        frequency = association[unit["association"]]["assessment_frequency"]
        assert per_unit[unit["key"]] == PERIODS_IN_24_MONTHS[frequency]

    for event in assessments:
        of = association[event["association"]]
        frequency = of["assessment_frequency"]
        period = event["period"]
        assert re.fullmatch(PERIOD_LABEL[frequency], period)
        assert event["date"] == event["due_date"]
        year = period[:4]
        if frequency == "monthly":
            first_month = int(period[5:])
        elif frequency == "quarterly":
            first_month = 3 * int(period[6:]) - 2
        else:
            first_month = 1
        assert event["due_date"] == f"{year}-{first_month:02d}-01"
        monthly = of[f"assessment_cents_{year}"]
        assert event["amount_cents"] == monthly * MONTHS_IN_PERIOD[frequency]


def test_payments_match_their_assessments(full_world: Written) -> None:
    """A payment is for the assessment's amount, by ach, check or card, and
    is dated from 10 days before the due date (never before 2025-01-01)
    through 120 days after it."""
    assessment = {
        (event["unit"], event["period"]): event
        for event in _of_type(full_world, "assessment_due")
    }
    first_day = date(2025, 1, 1)
    for event in _of_type(full_world, "payment_received"):
        billed = assessment[(event["unit"], event["applies_to_period"])]
        assert event["association"] == billed["association"]
        assert event["amount_cents"] == billed["amount_cents"]
        assert event["method"] in ("ach", "check", "card")
        due = date.fromisoformat(billed["due_date"])
        paid = date.fromisoformat(event["date"])
        assert max(first_day, due - timedelta(days=10)) <= paid
        assert paid <= due + timedelta(days=120)


def test_payment_timing_and_method_shares(full_world: Written) -> None:
    """Of all assessments about 88% are paid by the due date, 7% up to 30
    days late and under 3% later; payments are about 55% ach, 30% check and
    15% card. Each band is several deviations wide for 89,000 assessments."""
    assessments = _of_type(full_world, "assessment_due")
    due = {
        (e["unit"], e["period"]): date.fromisoformat(e["due_date"]) for e in assessments
    }
    payments = _of_type(full_world, "payment_received")
    late_by = [
        (date.fromisoformat(e["date"]) - due[(e["unit"], e["applies_to_period"])]).days
        for e in payments
    ]
    on_time = sum(1 for days in late_by if days <= 0)
    late = sum(1 for days in late_by if 1 <= days <= 30)
    very_late = sum(1 for days in late_by if days >= 31)
    assert _share(on_time, len(assessments), 870, 890)
    assert _share(late, len(assessments), 60, 80)
    assert _share(very_late, len(assessments), 20, 30)
    assert min(late_by) == -10
    assert max(late_by) == 120

    methods = Counter(event["method"] for event in payments)
    assert _share(methods["ach"], len(payments), 535, 565)
    assert _share(methods["check"], len(payments), 285, 315)
    assert _share(methods["card"], len(payments), 135, 165)


# Invoices


def test_invoices_per_association_and_month(full_world: Written) -> None:
    """Each association gets min(60, max(10, 8 + (units + 4) // 8)) invoices
    in each of the 24 months."""
    units_in = _units_in(full_world.world)
    per_month = Counter(
        (event["association"], event["date"][:7])
        for event in _of_type(full_world, "vendor_invoice_received")
    )
    assert len(per_month) == 50 * 24
    for (association, _), count in per_month.items():
        assert count == min(60, max(10, 8 + (units_in[association] + 4) // 8))


def test_invoices_follow_the_vendor_and_trade_rules(full_world: Written) -> None:
    """An invoice's vendor does the invoice's trade, the weight is inside the
    trade's range and the amount is above zero, the description is one of
    the trade's texts, and each vendor's invoice numbers count from 00001 in
    the order they were made."""
    trade_of = {v["key"]: v["trade"] for v in full_world.world["vendors"]}
    texts = load_templates()
    numbered: dict[str, int] = {}
    invoices = _of_type(full_world, "vendor_invoice_received")
    for event in invoices:
        trade = event["trade"]
        assert trade_of[event["vendor"]] == trade
        lowest, highest = INVOICE_CENTS[trade]
        assert lowest <= event["weight"] <= highest
        assert event["amount_cents"] > 0
        assert event["description"] in texts[f"invoice_{trade}"]
        numbered[event["vendor"]] = numbered.get(event["vendor"], 0) + 1
        assert event["invoice_number"] == (
            f"INV-{event['vendor']}-{numbered[event['vendor']]:05d}"
        )
    # Every vendor is used, and about 1 invoice in 40 is for a major trade.
    assert sorted(numbered) == sorted(trade_of)
    major = sum(1 for e in invoices if e["trade"] in ("roofing", "painting", "paving"))
    assert _share(major, len(invoices), 15, 35)
    assert sorted({event["trade"] for event in invoices}) == sorted(INVOICE_CENTS)


# Service requests, violations and architectural requests


def test_service_requests_per_month_and_shares(full_world: Written) -> None:
    """Exactly 6 per association per month; about 1 in 5 has no unit;
    channels split about 50/30/20 and categories about 40/25/15/10/10; the
    text is one of the category's texts."""
    requests = _of_type(full_world, "service_request")
    per_month = Counter((e["association"], e["date"][:7]) for e in requests)
    assert len(per_month) == 50 * 24
    assert set(per_month.values()) == {6}

    total = len(requests)
    assert _share(sum(1 for e in requests if e["unit"] is None), total, 170, 230)
    channels = Counter(e["channel"] for e in requests)
    assert sorted(channels) == ["email", "phone", "portal"]
    assert _share(channels["email"], total, 470, 530)
    assert _share(channels["portal"], total, 270, 330)
    assert _share(channels["phone"], total, 170, 230)
    categories = Counter(e["category"] for e in requests)
    assert sorted(categories) == ["amenity", "billing", "maintenance", "other", "rules"]
    assert _share(categories["maintenance"], total, 370, 430)
    assert _share(categories["billing"], total, 220, 280)
    assert _share(categories["rules"], total, 125, 175)
    assert _share(categories["amenity"], total, 80, 120)
    assert _share(categories["other"], total, 80, 120)

    texts = load_templates()
    for event in requests:
        assert event["text"] in texts[f"service_request_{event['category']}"]


@pytest.mark.parametrize(
    ("kind", "per_association", "value_field", "text_field", "template", "values"),
    [
        (
            "violation_observed",
            13,
            "category",
            "note",
            "violation",
            ["exterior", "landscaping", "noise", "parking", "pets", "trash"],
        ),
        (
            "arc_request_submitted",
            10,
            "project_type",
            "description",
            "arc",
            ["addition", "fence", "landscaping", "paint", "roof", "solar"],
        ),
    ],
)
def test_violations_and_architectural_requests(
    full_world: Written,
    kind: str,
    per_association: int,
    value_field: str,
    text_field: str,
    template: str,
    values: list[str],
) -> None:
    """Exactly 13 violations and 10 architectural requests per association;
    each has one of its six categories or project types and one of that
    value's texts; dates spread over both years."""
    events = _of_type(full_world, kind)
    per = Counter(event["association"] for event in events)
    assert len(per) == 50
    assert set(per.values()) == {per_association}
    assert sorted({event[value_field] for event in events}) == values
    texts = load_templates()
    for event in events:
        assert event[text_field] in texts[f"{template}_{event[value_field]}"]
    years = Counter(event["date"][:4] for event in events)
    assert sorted(years) == ["2025", "2026"]
    assert _share(years["2025"], len(events), 400, 600)
