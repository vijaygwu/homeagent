"""The generator's parameters agree with the database and with each other."""

import re

from accounts.models import STAFF_ROLES
from tenancy.models import ASSOCIATION_KINDS, BOARD_TITLES, VENDOR_TRADES
from world import params
from world.generator import TEMPLATE_DIR, day_string, days_in_month, load_templates


def test_value_lists_match_the_database() -> None:
    """Every kind, state, board title, trade and staff role the generator can
    emit is one the database's check constraints accept."""
    assert list(params.TRADES) == VENDOR_TRADES
    assert sorted(params.KIND_SUFFIX) == sorted(ASSOCIATION_KINDS)
    titles = [*params.BOARD_TITLES, params.BOARD_TITLE_AFTER]
    assert sorted(titles) == sorted(BOARD_TITLES)
    for scale in params.SCALES.values():
        assert {kind for kind, _ in scale.kinds} <= set(ASSOCIATION_KINDS)
        assert {role for _, _, role in scale.staff} <= set(STAFF_ROLES)
        assert all(re.fullmatch(r"[A-Z]{2}", state) for state, _ in scale.states)


def test_scales_count_the_same_associations_in_every_column() -> None:
    """Full scale has 50 associations and small has 3, whether counted by
    state, by kind or by assessment frequency."""
    for scale, expected in ((params.FULL, 50), (params.SMALL, 3)):
        for column in (scale.states, scale.kinds, scale.frequencies):
            assert sum(count for _, count in column) == expected


def test_full_scale_columns_are_the_specified_splits() -> None:
    """The full-scale splits are the spec's: 20/15/15, 25/15/10 and 35/10/5."""
    assert params.FULL.states == (("FL", 20), ("TX", 15), ("CA", 15))
    assert params.FULL.kinds == (("hoa", 25), ("condo", 15), ("townhome", 10))
    assert params.FULL.frequencies == (
        ("monthly", 35),
        ("quarterly", 10),
        ("annual", 5),
    )


def test_staff_keys_and_emails_are_unique_and_lowercase() -> None:
    """No scale lists a staff key or email twice, every manager an association
    can be assigned to exists, and emails are lowercase `@example.com`."""
    for scale in params.SCALES.values():
        keys = [key for key, _, _ in scale.staff]
        emails = [email for _, email, _ in scale.staff]
        assert len(set(keys)) == len(keys)
        assert len(set(emails)) == len(emails)
        assert all(e == e.lower() and e.endswith("@example.com") for e in emails)
        for number in range(1, scale.managers + 1):
            assert (
                f"staff-manager-{number}",
                f"manager{number}@example.com",
                "manager",
            ) in scale.staff


def test_every_trade_has_an_invoice_range_and_one_group() -> None:
    """Each of the 12 trades has an amount range with lowest below highest,
    and the major trades are three of the twelve."""
    assert sorted(params.INVOICE_CENTS) == sorted(params.TRADES)
    assert all(lowest < highest for lowest, highest in params.INVOICE_CENTS.values())
    assert set(params.MAJOR_TRADES) < set(params.TRADES)
    assert len(params.MAJOR_TRADES) == 3
    assert len(params.TRADES) == 12


def test_percent_tables_rise_to_100() -> None:
    """Every table read with randrange(100) has rising bounds ending at 100,
    so no draw falls off its end."""
    tables = (params.PAYMENT_METHODS, params.CHANNELS, params.SERVICE_CATEGORIES)
    for table in tables:
        bounds = [below for below, _ in table]
        assert bounds == sorted(set(bounds))
        assert bounds[-1] == 100
    payment_bounds = [
        params.PAID_EARLY_BELOW,
        params.PAID_LATE_BELOW,
        params.PAID_VERY_LATE_BELOW,
    ]
    assert payment_bounds == sorted(set(payment_bounds))
    assert payment_bounds[-1] < 100


def test_calendar_is_24_months_and_730_days() -> None:
    """DAYS is the length of the MONTHS months from 2025-01-01, and the last
    day is 2026-12-31."""
    assert params.MONTHS == 24
    assert sum(days_in_month(month) for month in range(params.MONTHS)) == params.DAYS
    assert params.DAYS == 730
    assert day_string(params.DAYS - 1) == "2026-12-31"


def test_template_files_hold_enough_plain_texts() -> None:
    """Each template file has its minimum number of texts, every text is a
    non-empty, trimmed, single-spaced ASCII line of at most 200 characters,
    no file repeats a text, and the folder holds no other text file."""
    texts = load_templates()
    assert len(texts) == 5 + 12 + 6 + 6
    for name, lines in texts.items():
        minimum = (
            params.SERVICE_REQUEST_TEMPLATE_MIN
            if name.startswith("service_request_")
            else params.OTHER_TEMPLATE_MIN
        )
        assert len(lines) >= minimum, name
        assert len(set(lines)) == len(lines), name
        for line in lines:
            assert line and line == line.strip(), (name, line)
            assert line.isascii() and len(line) <= 200, (name, line)
            assert "  " not in line and "\t" not in line, (name, line)
    assert params.SERVICE_REQUEST_TEMPLATE_MIN == 8
    assert params.OTHER_TEMPLATE_MIN == 3
    on_disk = sorted(path.name for path in TEMPLATE_DIR.glob("*.txt"))
    assert on_disk == sorted(f"{name}.txt" for name in texts)
