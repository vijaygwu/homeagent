"""The three ledger commands, in process and over HTTP (L2-8a to L2-15)."""

import datetime
import itertools
from typing import Any
from uuid import UUID, uuid4

import pytest

from actions.actor import Actor
from actions.models import CommandResult, Proposal
from actions.tests.world import (
    ROLES,
    World,
    audit_entry_of,
    post_command,
    table_counts,
)
from audit.models import AuditEntry
from conftest import executed, run_command
from ledger.balances import account_balances, fund_totals
from ledger.models import Account, Fund, JournalEntry, JournalLine, Period
from ledger.tests.books import (
    OPERATING_PAIR,
    TWO_FUNDS,
    Books,
    close_period,
    journal,
    new_association,
    new_books,
    set_up_payload,
    stored_lines,
)
from tenancy.context import set_company

# The parent spec's chart, with the two accounts M1 child 7 adds for bank
# fees and interest income, copied by hand so that a change to the chart has
# to be made in two places: fund | code | role | name | type | sub-ledger.
STANDARD_CHART = """
operating | 1000 | operating_cash | Operating cash | asset | none
operating | 1200 | assessments_receivable | Assessments receivable | asset | owner
operating | 2000 | operating_payable | Accounts payable | liability | vendor
operating | 2100 | prepaid_assessments | Prepaid assessments | liability | owner
operating | 2900 | due_to_reserve | Due to (from) reserve fund | liability | none
operating | 3000 | operating_fund_balance | Operating fund balance | equity | none
operating | 4000 | operating_assessment_revenue | Assessments | revenue | none
operating | 6100 | expense_landscaping | Landscaping | expense | none
operating | 6110 | expense_pool | Pool | expense | none
operating | 6120 | expense_janitorial | Janitorial | expense | none
operating | 6130 | expense_pest_control | Pest control | expense | none
operating | 6200 | expense_plumbing | Plumbing | expense | none
operating | 6210 | expense_electrical | Electrical | expense | none
operating | 6220 | expense_hvac | Heating and cooling | expense | none
operating | 6230 | expense_general_handyman | General repairs | expense | none
operating | 6240 | expense_tree_service | Tree service | expense | none
operating | 6300 | expense_bank_fees | Bank fees | expense | none
reserve | 1500 | reserve_cash | Reserve cash | asset | none
reserve | 1900 | due_from_operating | Due from (to) operating fund | asset | none
reserve | 2500 | reserve_payable | Accounts payable, reserve | liability | vendor
reserve | 3500 | reserve_fund_balance | Replacement fund balance | equity | none
reserve | 4500 | reserve_assessment_revenue | Reserve assessments | revenue | none
reserve | 4600 | reserve_interest_income | Interest income | revenue | none
reserve | 7100 | expense_roofing | Roofing | expense | none
reserve | 7200 | expense_painting | Painting | expense | none
reserve | 7300 | expense_paving | Paving | expense | none
"""

MISSING = "01960000-0000-7000-8000-00000000dead"


def _standard_chart() -> list[tuple[str, ...]]:
    return sorted(
        tuple(cell.strip() for cell in row.split("|"))
        for row in STANDARD_CHART.strip().splitlines()
    )


def _chart_of(association_id: UUID) -> list[tuple[str, ...]]:
    return sorted(
        Account.objects.filter(association_id=association_id).values_list(
            "fund__code", "code", "role", "name", "type", "subledger"
        )
    )


def _periods_of(association_id: UUID) -> list[tuple[Any, ...]]:
    return list(
        Period.objects.filter(association_id=association_id)
        .order_by("first_day")
        .values_list(
            "first_day",
            "last_day",
            "status",
            "closed_at",
            "closed_by_type",
            "closed_by_id",
        )
    )


def _ledger_counts(association_id: UUID) -> tuple[int, int, int, int, int]:
    """(funds, accounts, periods, entries, lines) of an association."""
    scope = {"association_id": association_id}
    return (
        Fund.objects.filter(**scope).count(),
        Account.objects.filter(**scope).count(),
        Period.objects.filter(**scope).count(),
        JournalEntry.objects.filter(**scope).count(),
        JournalLine.objects.filter(**scope).count(),
    )


# --- L2-8a: the first period --------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("first_period", "first_span", "last_span"),
    [
        ("2000-01", ("2000-01-01", "2000-01-31"), ("2000-12-01", "2000-12-31")),
        ("2099-01", ("2099-01-01", "2099-01-31"), ("2099-12-01", "2099-12-31")),
    ],
)
def test_first_period_at_either_end_gives_twelve_periods(
    world: World,
    first_period: str,
    first_span: tuple[str, str],
    last_span: tuple[str, str],
) -> None:
    """A ledger may start in 2000-01 and in 2099-01, and has twelve
    consecutive open periods either way, the last being December."""
    association_id = new_association(world.admin)
    result = executed(
        "set_up_ledger", set_up_payload(association_id, first_period), world.admin
    )
    periods = _periods_of(association_id)
    assert len(periods) == 12
    spans = [(first.isoformat(), last.isoformat()) for first, last, *_ in periods]
    assert (spans[0], spans[-1]) == (first_span, last_span)
    assert [first[5:7] for first, _ in spans] == [f"{m:02d}" for m in range(1, 13)]
    for earlier, later in itertools.pairwise(periods):
        assert later[0] == earlier[1] + datetime.timedelta(days=1)
    assert all(period[2:] == ("open", None, None, None) for period in periods)
    first_id = Period.objects.get(
        association_id=association_id, first_day=first_span[0]
    ).id
    assert result["first_period_id"] == str(first_id)
    if first_period == "2000-01":
        # 2000 was a leap year.
        assert spans[1] == ("2000-02-01", "2000-02-29")


@pytest.mark.django_db
@pytest.mark.parametrize(
    "first_period",
    [
        "2099-02",
        "2099-12",
        "1999-12",
        "2100-01",
        "0000-01",
        "2025-13",
        "2025-1",
        "2025-01-01",
    ],
)
def test_first_period_outside_the_bounds_is_a_validation_error(
    world: World, first_period: str
) -> None:
    """A first period after 2099-01, outside 2000 to 2099, or not written
    YYYY-MM ends `rejected_invalid / validation_error` and creates nothing."""
    association_id = new_association(world.admin)
    before = table_counts()
    outcome = run_command(
        "set_up_ledger", set_up_payload(association_id, first_period), world.admin
    )
    assert (outcome.outcome, outcome.error_code) == (
        "rejected_invalid",
        "validation_error",
    )
    assert outcome.detail is not None
    assert outcome.detail.startswith("payload.first_period: ")
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}
    assert _ledger_counts(association_id) == (0, 0, 0, 0, 0)


# --- L2-9: set_up_ledger ------------------------------------------------------


@pytest.mark.django_db
def test_set_up_ledger_creates_the_standard_chart_periods_and_opening_entry(
    world: World,
) -> None:
    """On a fresh association: 2 funds, the 26 accounts of the parent's
    chart exactly, 12 open periods, and one opening entry of four lines."""
    association_id = new_association(world.admin)
    client = world.client("accountant")

    response = post_command(
        client,
        "set_up_ledger",
        set_up_payload(association_id, "2025-07", operating=123_456, reserve=7_890_00),
    )

    assert response.status_code == 200, response.content
    result = response.json()["result"]
    set_company(world.company.id)
    assert set(result) == {
        "operating_fund_id",
        "reserve_fund_id",
        "first_period_id",
        "opening_entry_id",
    }
    funds = dict(
        Fund.objects.filter(association_id=association_id).values_list("code", "id")
    )
    assert set(funds) == {"operating", "reserve"}
    assert result["operating_fund_id"] == str(funds["operating"])
    assert result["reserve_fund_id"] == str(funds["reserve"])
    assert sorted(
        Fund.objects.filter(association_id=association_id).values_list("code", "name")
    ) == [("operating", "Operating fund"), ("reserve", "Reserve fund")]

    chart = _chart_of(association_id)
    assert len(chart) == 26
    assert chart == _standard_chart()

    periods = _periods_of(association_id)
    assert [(first.isoformat(), last.isoformat()) for first, last, *_ in periods] == [
        ("2025-07-01", "2025-07-31"),
        ("2025-08-01", "2025-08-31"),
        ("2025-09-01", "2025-09-30"),
        ("2025-10-01", "2025-10-31"),
        ("2025-11-01", "2025-11-30"),
        ("2025-12-01", "2025-12-31"),
        ("2026-01-01", "2026-01-31"),
        ("2026-02-01", "2026-02-28"),
        ("2026-03-01", "2026-03-31"),
        ("2026-04-01", "2026-04-30"),
        ("2026-05-01", "2026-05-31"),
        ("2026-06-01", "2026-06-30"),
    ]
    assert all(period[2:] == ("open", None, None, None) for period in periods)
    first_period = Period.objects.get(pk=result["first_period_id"])
    assert first_period.first_day == datetime.date(2025, 7, 1)

    entry = JournalEntry.objects.get(association_id=association_id)
    assert result["opening_entry_id"] == str(entry.id)
    assert (entry.kind, entry.memo, entry.entry_date, entry.line_count) == (
        "opening",
        "Opening balances",
        datetime.date(2025, 7, 1),
        4,
    )
    assert entry.period_id == first_period.id
    assert entry.reverses_entry_id is None
    assert stored_lines(entry.id) == [
        (1, "operating_cash", "operating", 123_456),
        (2, "operating_fund_balance", "operating", -123_456),
        (3, "reserve_cash", "reserve", 789_000),
        (4, "reserve_fund_balance", "reserve", -789_000),
    ]
    assert set(fund_totals(association_id, datetime.date(2025, 7, 1)).values()) == {0}
    assert _ledger_counts(association_id) == (2, 26, 12, 1, 4)


@pytest.mark.django_db
def test_set_up_ledger_twice_is_refused_and_changes_nothing(world: World) -> None:
    """A second call for the same association ends `rejected_invalid /
    already_set_up`, 409 over HTTP, and no row but its audit entry appears."""
    association_id = new_association(world.admin)
    payload = set_up_payload(association_id, "2025-01", operating=500, reserve=900)
    executed("set_up_ledger", payload, world.admin)
    before = table_counts()
    stored = journal(association_id)

    again = run_command("set_up_ledger", payload, world.admin)
    assert (again.outcome, again.error_code, again.detail) == (
        "rejected_invalid",
        "already_set_up",
        "already_set_up",
    )
    # Other amounts and another first period are refused the same way.
    response = post_command(
        world.client("admin"),
        "set_up_ledger",
        set_up_payload(association_id, "2026-01"),
    )
    assert response.status_code == 409
    assert response.json()["error_code"] == "already_set_up"

    set_company(world.company.id)
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 2}
    assert _ledger_counts(association_id) == (2, 26, 12, 1, 4)
    assert journal(association_id) == stored
    # The association the fixture set up is refused as well.
    fixture = run_command(
        "set_up_ledger", set_up_payload(world.association_id), world.admin
    )
    assert fixture.error_code == "already_set_up"


@pytest.mark.django_db
def test_set_up_ledger_posts_an_opening_entry_only_for_amounts_above_zero(
    world: World,
) -> None:
    """With both amounts zero there is no entry; with one, the entry has
    that fund's two lines."""
    empty = new_association(world.admin)
    result = executed("set_up_ledger", set_up_payload(empty), world.admin)
    assert result["opening_entry_id"] is None
    assert _ledger_counts(empty) == (2, 26, 12, 0, 0)

    reserve_only = new_association(world.admin)
    result = executed(
        "set_up_ledger", set_up_payload(reserve_only, reserve=4_200), world.admin
    )
    assert stored_lines(UUID(result["opening_entry_id"])) == [
        (1, "reserve_cash", "reserve", 4_200),
        (2, "reserve_fund_balance", "reserve", -4_200),
    ]
    operating_only = new_association(world.admin)
    result = executed(
        "set_up_ledger", set_up_payload(operating_only, operating=1), world.admin
    )
    assert stored_lines(UUID(result["opening_entry_id"])) == [
        (1, "operating_cash", "operating", 1),
        (2, "operating_fund_balance", "operating", -1),
    ]


# --- L2-10: post_journal_entry ------------------------------------------------


@pytest.mark.django_db
def test_post_journal_entry_in_two_funds(world: World, books: Books) -> None:
    """Balanced lines in two funds end `executed`, and the stored lines
    carry the payload's signs, each account's fund, and the payload's order."""
    payload = books.entry(
        *TWO_FUNDS, entry_date="2025-03-10", memo="  Landscaping and a transfer in  "
    )
    response = post_command(world.client("accountant"), "post_journal_entry", payload)

    assert response.status_code == 200, response.content
    body = response.json()
    assert set(body["result"]) == {"entry_id"}
    set_company(world.company.id)
    entry = JournalEntry.objects.get(pk=body["result"]["entry_id"])
    assert (entry.kind, entry.memo, entry.entry_date, entry.line_count) == (
        "general",
        "Landscaping and a transfer in",
        datetime.date(2025, 3, 10),
        4,
    )
    assert entry.association_id == books.association_id
    assert entry.period_id == books.periods["2025-03"].id
    assert stored_lines(entry.id) == [
        (1, "expense_landscaping", "operating", 700),
        (2, "operating_cash", "operating", -700),
        (3, "reserve_cash", "reserve", 300),
        (4, "reserve_fund_balance", "reserve", -300),
    ]
    lines = JournalLine.objects.filter(entry=entry)
    assert all(
        (line.subledger, line.unit_id, line.vendor_id) == ("none", None, None)
        and line.association_id == books.association_id
        for line in lines
    )
    assert set(
        fund_totals(books.association_id, datetime.date(2025, 12, 31)).values()
    ) == {0}
    # The response and the audit entry never show a sign.
    recorded = AuditEntry.objects.get(pk=body["audit_id"]).payload
    assert [(line["side"], line["amount_cents"]) for line in recorded["lines"]] == [
        ("debit", 700),
        ("credit", 700),
        ("debit", 300),
        ("credit", 300),
    ]


@pytest.mark.django_db
def test_post_journal_entry_may_repeat_an_account_and_move_both_interfund_accounts(
    world: World, books: Books
) -> None:
    """An account may appear on several lines, and an entry that moves
    `due_to_reserve` and `due_from_operating` by the same amount is posted."""
    result = executed(
        "post_journal_entry",
        books.entry(
            ("expense_pool", "debit", 60),
            ("expense_pool", "debit", 40),
            ("operating_cash", "credit", 100),
            ("operating_assessment_revenue", "debit", 250),
            ("due_to_reserve", "credit", 250),
            ("due_from_operating", "debit", 250),
            ("reserve_assessment_revenue", "credit", 250),
        ),
        world.actors["admin"],
    )
    assert [cents for _, _, _, cents in stored_lines(UUID(result["entry_id"]))] == [
        60,
        40,
        -100,
        250,
        -250,
        250,
        -250,
    ]
    balances = account_balances(books.association_id, datetime.date(2025, 12, 31))
    assert balances[books.accounts["due_to_reserve"].id] == -250
    assert balances[books.accounts["due_from_operating"].id] == 250


# --- L2-11: what post_journal_entry refuses -----------------------------------

# name -> (rows, entry date, expected error code, HTTP status)
REFUSALS: dict[str, tuple[tuple[tuple[str, str, int], ...], str, str, int]] = {
    "unbalanced in total": (
        (("expense_plumbing", "debit", 1_000), ("operating_cash", "credit", 999)),
        "2025-03-10",
        "unbalanced",
        409,
    ),
    "unbalanced inside a fund": (
        (("operating_cash", "debit", 500), ("reserve_fund_balance", "credit", 500)),
        "2025-03-10",
        "unbalanced",
        409,
    ),
    "due_from_operating without due_to_reserve": (
        (("due_from_operating", "debit", 500), ("reserve_fund_balance", "credit", 500)),
        "2025-03-10",
        "unbalanced",
        409,
    ),
    "a sub-ledger account": (
        (
            ("assessments_receivable", "debit", 500),
            ("operating_assessment_revenue", "credit", 500),
        ),
        "2025-03-10",
        "subledger_account",
        409,
    ),
    "a payable account": (
        (("expense_roofing", "debit", 500), ("reserve_payable", "credit", 500)),
        "2025-03-10",
        "subledger_account",
        409,
    ),
    "a date before the first period": (
        OPERATING_PAIR,
        "2024-12-31",
        "no_period",
        409,
    ),
    "a date after the last period": (OPERATING_PAIR, "2026-01-01", "no_period", 409),
    "a date in a closed period": (OPERATING_PAIR, "2025-02-14", "period_closed", 409),
}


@pytest.mark.django_db
@pytest.mark.parametrize("case", REFUSALS)
def test_post_journal_entry_refusals(world: World, books: Books, case: str) -> None:
    """Each refusal ends `rejected_invalid` with its code, in process and
    over HTTP, and writes no entry."""
    rows, entry_date, code, status = REFUSALS[case]
    close_period(books.periods["2025-02"].id)
    payload = books.entry(*rows, entry_date=entry_date)
    before = table_counts()
    stored = journal(books.association_id)

    outcome = run_command("post_journal_entry", payload, world.admin)
    assert (outcome.outcome, outcome.error_code, outcome.detail) == (
        "rejected_invalid",
        code,
        code,
    )
    assert audit_entry_of(outcome).error_code == code
    response = post_command(world.client("admin"), "post_journal_entry", payload)
    assert response.status_code == status
    assert (response.json()["outcome"], response.json()["error_code"]) == (
        "rejected_invalid",
        code,
    )

    set_company(world.company.id)
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 2}
    assert journal(books.association_id) == stored


@pytest.mark.django_db
def test_post_journal_entry_refuses_accounts_of_another_association(
    world: World, books: Books
) -> None:
    """An account of another association ends `wrong_association`, whether
    that association has a ledger or the named one has none; an unknown
    account ends `not_found`."""
    other = new_books(world.admin)
    no_ledger = new_association(world.admin)
    before = table_counts()
    stored = journal(books.association_id), journal(other.association_id)

    mixed = books.entry(*OPERATING_PAIR)
    mixed["lines"][1]["account_id"] = other.account_id("operating_cash")
    # Every account is the other association's: balanced there, posted here.
    foreign = {
        **other.entry(*OPERATING_PAIR),
        "association_id": str(books.association_id),
    }
    # The named association has no ledger, so no account can be its own.
    unset = {**books.entry(*OPERATING_PAIR), "association_id": str(no_ledger)}
    for payload in (mixed, foreign, unset):
        outcome = run_command("post_journal_entry", payload, world.admin)
        assert (outcome.outcome, outcome.error_code) == (
            "rejected_invalid",
            "wrong_association",
        )
    response = post_command(world.client("admin"), "post_journal_entry", mixed)
    assert (response.status_code, response.json()["error_code"]) == (
        409,
        "wrong_association",
    )

    unknown = books.entry(*OPERATING_PAIR)
    unknown["lines"][0]["account_id"] = MISSING
    outcome = run_command("post_journal_entry", unknown, world.admin)
    assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", "not_found")
    response = post_command(world.client("admin"), "post_journal_entry", unknown)
    assert (response.status_code, response.json()["error_code"]) == (404, "not_found")

    set_company(world.company.id)
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 6}
    assert (journal(books.association_id), journal(other.association_id)) == stored


@pytest.mark.django_db
def test_invalid_ledger_payloads_over_http_are_422_and_audited(
    world: World, books: Books
) -> None:
    """A payload the types refuse answers 422 `validation_error` over HTTP,
    writes one audit entry and nothing else."""
    client = world.client("admin")
    one_line = books.entry(("operating_cash", "debit", 100))
    zero = books.entry(("expense_pool", "debit", 0), ("operating_cash", "credit", 0))
    signed = books.entry(*OPERATING_PAIR)
    signed["lines"][1] = {
        "account_id": books.account_id("operating_cash"),
        "amount_cents": -1_250,
    }
    cases: list[tuple[str, dict[str, Any], str]] = [
        ("post_journal_entry", one_line, "payload.lines: too_short"),
        (
            "post_journal_entry",
            zero,
            (
                "payload.lines.0.amount_cents: greater_than_equal; "
                "payload.lines.1.amount_cents: greater_than_equal"
            ),
        ),
        (
            "post_journal_entry",
            signed,
            (
                "payload.lines.1.side: missing; "
                "payload.lines.1.amount_cents: greater_than_equal"
            ),
        ),
        (
            "post_journal_entry",
            books.entry(*OPERATING_PAIR, entry_date="2025-03"),
            "payload.entry_date: date_format",
        ),
        (
            "set_up_ledger",
            set_up_payload(books.association_id, "2025-1"),
            "payload.first_period: string_pattern_mismatch",
        ),
        (
            "reverse_journal_entry",
            {"entry_id": str(uuid4()), "entry_date": "2025-03-10", "memo": ""},
            "payload.memo: string_too_short",
        ),
    ]
    for name, payload, detail in cases:
        set_company(world.company.id)
        before = table_counts()
        response = post_command(client, name, payload)
        assert response.status_code == 422, (name, response.content)
        body = response.json()
        assert (body["outcome"], body["error_code"], body["detail"]) == (
            "rejected_invalid",
            "validation_error",
            detail,
        )
        set_company(world.company.id)
        assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}


# --- L2-12: reverse_journal_entry ---------------------------------------------


@pytest.mark.django_db
def test_reverse_journal_entry_posts_the_negated_lines(
    world: World, books: Books
) -> None:
    """A reversal carries every line negated, in the same order; original
    and reversal sum to zero per account; a second reversal ends
    `already_reversed`; an opening entry and a reversal are `not_reversible`."""
    as_of = datetime.date(2025, 12, 31)
    balances_before = account_balances(books.association_id, as_of)
    original_id = UUID(
        executed("post_journal_entry", books.entry(*TWO_FUNDS), world.admin)["entry_id"]
    )
    # The original's month is closed; the correction goes into an open one.
    close_period(books.periods["2025-03"].id)

    response = post_command(
        world.client("accountant"),
        "reverse_journal_entry",
        {
            "entry_id": str(original_id),
            "entry_date": "2025-04-02",
            "memo": "Wrong month",
        },
    )

    assert response.status_code == 200, response.content
    set_company(world.company.id)
    reversal = JournalEntry.objects.get(pk=response.json()["result"]["entry_id"])
    assert (reversal.kind, reversal.memo, reversal.entry_date, reversal.line_count) == (
        "reversal",
        "Wrong month",
        datetime.date(2025, 4, 2),
        4,
    )
    assert reversal.reverses_entry_id == original_id
    assert reversal.period_id == books.periods["2025-04"].id
    assert stored_lines(reversal.id) == [
        (number, role, fund, -cents)
        for number, role, fund, cents in stored_lines(original_id)
    ]
    assert stored_lines(reversal.id)[0] == (1, "expense_landscaping", "operating", -700)
    # Together they change no account, and before the reversal's date the
    # original still stands.
    assert account_balances(books.association_id, as_of) == balances_before
    in_march = account_balances(books.association_id, datetime.date(2025, 3, 31))
    assert in_march[books.accounts["expense_landscaping"].id] == 700
    assert set(fund_totals(books.association_id, as_of).values()) == {0}

    before = table_counts()
    stored = journal(books.association_id)
    refusals = [
        (original_id, "already_reversed"),
        (reversal.id, "not_reversible"),
        (JournalEntry.objects.get(kind="opening").id, "not_reversible"),
    ]
    for entry_id, code in refusals:
        payload = {
            "entry_id": str(entry_id),
            "entry_date": "2025-04-03",
            "memo": "Again",
        }
        outcome = run_command("reverse_journal_entry", payload, world.admin)
        assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", code)
        response = post_command(world.client("admin"), "reverse_journal_entry", payload)
        assert (response.status_code, response.json()["error_code"]) == (409, code)
    set_company(world.company.id)
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 6}
    assert journal(books.association_id) == stored


@pytest.mark.django_db
def test_reverse_journal_entry_needs_an_open_period_and_a_known_entry(
    world: World, books: Books
) -> None:
    """A reversal dated in a closed month or outside every period is
    refused and the entry can still be reversed afterwards; an unknown entry
    ends `not_found`."""
    original_id = executed(
        "post_journal_entry", books.entry(*OPERATING_PAIR), world.admin
    )["entry_id"]
    close_period(books.periods["2025-02"].id)
    stored = journal(books.association_id)

    def reverse(entry_id: str, entry_date: str) -> tuple[str, str | None]:
        outcome = run_command(
            "reverse_journal_entry",
            {"entry_id": entry_id, "entry_date": entry_date, "memo": "Correction"},
            world.admin,
        )
        return outcome.outcome, outcome.error_code

    assert reverse(original_id, "2025-02-20") == ("rejected_invalid", "period_closed")
    assert reverse(original_id, "2026-01-01") == ("rejected_invalid", "no_period")
    assert reverse(MISSING, "2025-03-11") == ("rejected_invalid", "not_found")
    assert journal(books.association_id) == stored
    # Before the original's own date is allowed: the date is the caller's.
    assert reverse(original_id, "2025-03-01") == ("executed", None)
    assert JournalEntry.objects.filter(reverses_entry_id=original_id).count() == 1


# --- L2-13: who, through what, when -------------------------------------------


@pytest.mark.django_db
def test_entries_record_the_actor_the_command_and_the_request(
    world: World, books: Books
) -> None:
    """Every entry records the calling actor's type and id, the command's
    name and the request id of its audit entry: for a staff user over HTTP,
    for the system actor in process, and for an approved proposal, which
    records the approver and the proposed command."""
    # A staff user over HTTP.
    response = post_command(
        world.client("accountant"), "post_journal_entry", books.entry(*OPERATING_PAIR)
    )
    assert response.status_code == 200
    body = response.json()
    set_company(world.company.id)
    by_staff = JournalEntry.objects.get(pk=body["result"]["entry_id"])
    audit = AuditEntry.objects.get(pk=body["audit_id"])
    assert (by_staff.actor_type, by_staff.actor_id, by_staff.command_name) == (
        "staff",
        world.staff_ids["accountant"],
        "post_journal_entry",
    )
    assert by_staff.request_id == audit.request_id
    assert by_staff.posted_at is not None

    # The system actor in process, through each of the three commands.
    system = Actor.system(world.company.id)
    association_id = new_association(world.admin)
    outcomes = {
        "set_up_ledger": run_command(
            "set_up_ledger", set_up_payload(association_id, operating=100), system
        ),
        "post_journal_entry": run_command(
            "post_journal_entry", books.entry(*OPERATING_PAIR), system
        ),
    }
    posted = outcomes["post_journal_entry"].result
    assert posted is not None
    outcomes["reverse_journal_entry"] = run_command(
        "reverse_journal_entry",
        {"entry_id": posted["entry_id"], "entry_date": "2025-03-11", "memo": "Undo"},
        system,
    )
    for name, outcome in outcomes.items():
        assert outcome.outcome == "executed", (name, outcome)
        assert outcome.result is not None
        entry_id = outcome.result.get("entry_id") or outcome.result["opening_entry_id"]
        entry = JournalEntry.objects.get(pk=entry_id)
        assert (entry.actor_type, entry.actor_id, entry.command_name) == (
            "system",
            None,
            name,
        )
        assert entry.request_id == audit_entry_of(outcome).request_id
    requests = {audit_entry_of(outcome).request_id for outcome in outcomes.values()}
    assert len(requests) == 3

    # An agent's proposal, approved by the admin.
    proposal_id = world.propose("post_journal_entry", books.entry(*TWO_FUNDS))
    approval = run_command(
        "approve_proposal", {"proposal_id": str(proposal_id)}, world.admin
    )
    assert approval.outcome == "executed" and approval.result is not None
    approved = JournalEntry.objects.get(pk=approval.result["result"]["entry_id"])
    assert (approved.actor_type, approved.actor_id, approved.command_name) == (
        "staff",
        world.admin.id,
        "post_journal_entry",
    )
    approval_audit = audit_entry_of(approval)
    assert approval_audit.command_name == "approve_proposal"
    assert approved.request_id == approval_audit.request_id
    # The stored command's own audit entry shares that request id.
    stored_audit = AuditEntry.objects.get(
        command_name="post_journal_entry", proposal_id=proposal_id, outcome="executed"
    )
    assert stored_audit.request_id == approved.request_id


# --- L2-14: roles and agents --------------------------------------------------


def _valid_ledger_payloads(world: World, books: Books) -> dict[str, dict[str, Any]]:
    """A payload each ledger command can execute right now."""
    entry_id = executed(
        "post_journal_entry", books.entry(*OPERATING_PAIR), world.admin
    )["entry_id"]
    return {
        "set_up_ledger": set_up_payload(new_association(world.admin), operating=100),
        "post_journal_entry": books.entry(*TWO_FUNDS),
        "reverse_journal_entry": {
            "entry_id": entry_id,
            "entry_date": "2025-03-12",
            "memo": "Role check",
        },
    }


@pytest.mark.django_db
def test_ledger_role_matrix(world: World, books: Books) -> None:
    """`admin` and `accountant` get `executed` for all three commands;
    `manager` and `read_only` get `denied_permission` and nothing is posted."""
    wrong = []
    for role in ROLES:
        for name, payload in _valid_ledger_payloads(world, books).items():
            stored = JournalEntry.objects.count()
            outcome = run_command(name, payload, world.actors[role])
            allowed = role in ("admin", "accountant")
            expected: tuple[str, str | None] = (
                ("executed", None) if allowed else ("denied_permission", "forbidden")
            )
            if (outcome.outcome, outcome.error_code) != expected:
                wrong.append((name, role, outcome.outcome, outcome.error_code))
            assert JournalEntry.objects.count() == stored + (1 if allowed else 0)
    assert wrong == []
    # Over HTTP a denied call is 403.
    response = post_command(
        world.client("manager"), "post_journal_entry", books.entry(*OPERATING_PAIR)
    )
    assert (response.status_code, response.json()["error_code"]) == (403, "forbidden")


@pytest.mark.django_db
def test_an_agents_ledger_call_is_proposed_and_posts_only_when_approved(
    world: World, books: Books
) -> None:
    """At the default level an agent's call of each ledger command ends
    `proposed` with no entry and no ledger row; approving the proposal posts."""
    for name, payload in _valid_ledger_payloads(world, books).items():
        before = table_counts()
        outcome = run_command(name, payload, world.agent)
        assert outcome.outcome == "proposed", (name, outcome)
        assert outcome.result is not None
        assert table_counts() == {
            **before,
            "proposal": before["proposal"] + 1,
            "command_result": before["command_result"] + 1,
            "audit_entry": before["audit_entry"] + 1,
        }
        proposal = Proposal.objects.get(pk=outcome.result["proposal_id"])
        assert (proposal.command_name, proposal.status) == (name, "pending")
        assert proposal.association_id is not None

        entries = JournalEntry.objects.count()
        approval = run_command(
            "approve_proposal",
            {"proposal_id": str(proposal.id)},
            world.actors["accountant"],
        )
        assert approval.outcome == "executed", (name, approval)
        assert JournalEntry.objects.count() == entries + 1
        # A manager may approve proposals, but not these: the stored
        # command's roles decide.
    manager_try = world.propose("post_journal_entry", books.entry(*OPERATING_PAIR))
    denied = run_command(
        "approve_proposal", {"proposal_id": str(manager_try)}, world.actors["manager"]
    )
    assert (denied.outcome, denied.error_code) == ("denied_permission", "forbidden")
    assert Proposal.objects.get(pk=manager_try).status == "pending"


# --- L2-15: replays -----------------------------------------------------------


@pytest.mark.django_db
def test_a_replayed_ledger_call_posts_nothing_more(world: World, books: Books) -> None:
    """The same key and payload returns the stored result for each of the
    three commands, and no row is added."""
    for name, payload in _valid_ledger_payloads(world, books).items():
        key = f"replay-{name}"
        first = run_command(name, payload, world.admin, key)
        assert (first.outcome, first.replayed) == ("executed", False)
        after_first = table_counts()
        stored = journal(books.association_id)

        again = run_command(name, payload, world.admin, key)
        assert again.replayed is True
        assert (again.outcome, again.result, again.audit_id) == (
            first.outcome,
            first.result,
            first.audit_id,
        )
        over_http = post_command(world.client("admin"), name, payload, key)
        assert over_http.status_code == 200
        assert over_http.json()["result"] == first.result
        set_company(world.company.id)
        assert table_counts() == after_first
        assert journal(books.association_id) == stored
        assert CommandResult.objects.filter(idempotency_key=key).count() == 1

    # A refused post frees its key: the corrected call under it then posts.
    off = books.entry(("expense_pool", "debit", 10), ("operating_cash", "credit", 9))
    refused = run_command("post_journal_entry", off, world.admin, "retry-key")
    assert refused.error_code == "unbalanced"
    fixed = books.entry(("expense_pool", "debit", 10), ("operating_cash", "credit", 10))
    retried = run_command("post_journal_entry", fixed, world.admin, "retry-key")
    assert (retried.outcome, retried.replayed) == ("executed", False)
