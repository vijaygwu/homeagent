"""The three document commands, in process and over HTTP: billing an
assessment, taking an owner's payment, recording a vendor's invoice (L3-1 to
L3-11, L3-17, L3-18).

Every test here ends with the check of L3-12: see `every_scenario_ties`.
"""

import datetime
from collections.abc import Iterator
from typing import Any
from uuid import UUID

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
from conftest import TwoCompanies, executed, run_command
from ledger.balances import account_balances
from ledger.models import (
    Fund,
    JournalEntry,
    JournalLine,
    OwnerApplication,
    OwnerCharge,
    OwnerPayment,
    VendorBill,
)
from ledger.tests.books import (
    Books,
    check_constraints_now,
    close_period,
    journal,
    new_association,
    new_books,
)
from ledger.tests.documents import (
    applications_of,
    assert_ties,
    bill,
    bill_payload,
    day,
    document_lines,
    document_rows,
    entries_of,
    invoice,
    invoice_payload,
    new_vendor,
    no_problems,
    open_cents,
    pay,
    payment_payload,
    problems,
    raw_charge,
    raw_payment,
    unapplied_cents,
    unit_balances,
)
from tenancy.context import set_company

MISSING = "01960000-0000-7000-8000-00000000dead"


@pytest.fixture(autouse=True)
def every_scenario_ties(world: World) -> Iterator[None]:
    """L3-12: after every scenario in this module, in every association of
    the company that has a ledger, the four check functions return no
    problem and every fund sums to zero, as of every date from the earliest
    entry to the latest."""
    yield
    set_company(world.company.id)
    with_a_ledger = set(Fund.objects.values_list("association_id", flat=True))
    assert world.association_id in with_a_ledger
    for association_id in with_a_ledger:
        assert_ties(association_id)


@pytest.fixture
def fresh(world: World) -> Books:
    """A new association with a ledger for 2025, no opening balances and no
    entry."""
    return new_books(world.admin)


@pytest.fixture
def unit_id(world: World, fresh: Books) -> UUID:
    """A unit of the fresh association that has never been billed."""
    return world.fresh_unit(fresh.association_id)


def _state(association_id: UUID) -> tuple[Any, ...]:
    """Everything a refused call must leave as it was: the journal and the
    documents of an association, and the row counts of every table."""
    counts = table_counts()
    del counts["audit_entry"]
    return journal(association_id), document_rows(association_id), counts


def _refused(
    world: World, name: str, payload: dict[str, Any], code: str, status: int
) -> None:
    """The call ends `rejected_invalid` with `code`, in process and over
    HTTP with `status`, and each time writes one audit entry."""
    audits = AuditEntry.objects.count()
    outcome = run_command(name, payload, world.admin)
    assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", code), outcome
    assert audit_entry_of(outcome).error_code == code
    response = post_command(world.client("admin"), name, payload)
    assert response.status_code == status, response.content
    body = response.json()
    assert (body["outcome"], body["error_code"]) == ("rejected_invalid", code)
    set_company(world.company.id)
    assert AuditEntry.objects.count() == audits + 2


# --- L3-1: billing ------------------------------------------------------------


@pytest.mark.django_db
def test_bill_assessment_entry(world: World, fresh: Books, unit_id: UUID) -> None:
    """protects=a billed assessment splits between the funds exactly as
    specified;
    fails_when=any line's account, side or amount differs, or a fund does
    not balance;
    no_claim=one unit, one amount.
    """
    response = post_command(
        world.client("accountant"),
        "bill_assessment",
        bill_payload(unit_id, "2025-03", "2025-03-01", 34_700, 8_675),
    )

    assert response.status_code == 200, response.content
    result = response.json()["result"]
    set_company(world.company.id)
    assert set(result) == {"charge_id", "entry_id", "applied_cents"}
    assert result["applied_cents"] == 0
    # One entry, and it is the only one in these books.
    entry = JournalEntry.objects.get(association_id=fresh.association_id)
    assert str(entry.id) == result["entry_id"]
    assert (entry.kind, entry.memo, entry.entry_date, entry.line_count) == (
        "assessment",
        "Assessment 2025-03",
        datetime.date(2025, 3, 1),
        5,
    )
    assert entry.period_id == fresh.periods["2025-03"].id
    assert document_lines(entry.id) == [
        (1, "assessments_receivable", "operating", 34_700, unit_id, None),
        (2, "operating_assessment_revenue", "operating", -26_025, None, None),
        (3, "due_to_reserve", "operating", -8_675, None, None),
        (4, "due_from_operating", "reserve", 8_675, None, None),
        (5, "reserve_assessment_revenue", "reserve", -8_675, None, None),
    ]
    for fund in ("operating", "reserve"):
        in_fund = [line[3] for line in document_lines(entry.id) if line[2] == fund]
        assert sum(in_fund) == 0, fund

    # The charge row links to the entry.
    charge = OwnerCharge.objects.get(association_id=fresh.association_id)
    assert str(charge.id) == result["charge_id"]
    assert (
        charge.unit_id,
        charge.kind,
        charge.period_label,
        charge.due_date,
        charge.amount_cents,
        charge.reserve_cents,
        charge.entry_id,
    ) == (unit_id, "assessment", "2025-03", entry.entry_date, 34_700, 8_675, entry.id)
    assert charge.company_id == world.company.id
    assert open_cents(charge.id) == 34_700
    assert not OwnerApplication.objects.filter(unit_id=unit_id).exists()

    # Nothing is owed before the due date, and all of it from that day.
    assert unit_balances(fresh, unit_id, "2025-02-28") == (0, 0)
    assert unit_balances(fresh, unit_id, "2025-03-01") == (34_700, 0)
    balances = account_balances(fresh.association_id, day("2025-03-01"))
    assert {
        role: balances[fresh.accounts[role].id]
        for role in (
            "assessments_receivable",
            "operating_assessment_revenue",
            "due_to_reserve",
            "due_from_operating",
            "reserve_assessment_revenue",
        )
    } == {
        "assessments_receivable": 34_700,
        "operating_assessment_revenue": -26_025,
        "due_to_reserve": -8_675,
        "due_from_operating": 8_675,
        "reserve_assessment_revenue": -8_675,
    }


@pytest.mark.django_db
def test_bill_assessment_without_a_reserve_share_or_with_nothing_else(
    world: World, fresh: Books, unit_id: UUID
) -> None:
    """With `reserve_cents` of 0 the entry has two lines, both in the
    operating fund. When the whole amount is the reserve share, the operating
    revenue line is the one left out."""
    plain = bill(world.admin, unit_id, "2025-03", "2025-03-01", 34_700, 0)
    assert document_lines(UUID(plain["entry_id"])) == [
        (1, "assessments_receivable", "operating", 34_700, unit_id, None),
        (2, "operating_assessment_revenue", "operating", -34_700, None, None),
    ]
    assert JournalEntry.objects.get(pk=plain["entry_id"]).line_count == 2

    all_reserve = bill(world.admin, unit_id, "2025-Q2", "2025-04-01", 500, 500)
    assert document_lines(UUID(all_reserve["entry_id"])) == [
        (1, "assessments_receivable", "operating", 500, unit_id, None),
        (2, "due_to_reserve", "operating", -500, None, None),
        (3, "due_from_operating", "reserve", 500, None, None),
        (4, "reserve_assessment_revenue", "reserve", -500, None, None),
    ]
    # The smallest and the largest amounts a payload can carry.
    one_cent = bill(world.admin, unit_id, "2025-05", "2025-05-01", 1, 1)
    assert [line[3] for line in document_lines(UUID(one_cent["entry_id"]))] == [
        1,
        -1,
        1,
        -1,
    ]
    largest = bill(world.admin, unit_id, "2025", "2025-06-01", 10**12, 10**12 - 1)
    assert [line[3] for line in document_lines(UUID(largest["entry_id"]))] == [
        10**12,
        -1,
        -(10**12 - 1),
        10**12 - 1,
        -(10**12 - 1),
    ]


# --- L3-2: what bill_assessment refuses ---------------------------------------


@pytest.mark.django_db
def test_second_bill_for_the_same_unit_and_period_is_a_duplicate(
    world: World, fresh: Books, unit_id: UUID
) -> None:
    """A second bill for the same unit and period label ends
    `rejected_invalid / duplicate`, 409 over HTTP, and changes nothing,
    whatever its date and amounts; another unit and another label are
    billed."""
    bill(world.admin, unit_id, "2025-03", "2025-03-01", 34_700, 8_675)
    # A payment waiting in prepaid, which the refused bill must not touch.
    pay(world.admin, unit_id, "2025-03-02", 40_000)
    before = _state(fresh.association_id)

    _refused(
        world,
        "bill_assessment",
        bill_payload(unit_id, "2025-03", "2025-03-01", 34_700, 8_675),
        "duplicate",
        409,
    )
    _refused(
        world,
        "bill_assessment",
        bill_payload(unit_id, "2025-03", "2025-04-01", 99, 0),
        "duplicate",
        409,
    )
    assert _state(fresh.association_id) == before
    assert unapplied_cents(OwnerPayment.objects.get(unit_id=unit_id).id) == 5_300

    other_unit = world.fresh_unit(fresh.association_id)
    bill(world.admin, other_unit, "2025-03", "2025-03-01", 34_700, 8_675)
    bill(world.admin, unit_id, "2025-04", "2025-03-01", 34_700, 8_675)
    assert OwnerCharge.objects.filter(association_id=fresh.association_id).count() == 3


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("amounts", "detail"),
    [
        (
            {"amount_cents": 100, "reserve_cents": 101},
            "payload: reserve_exceeds_amount",
        ),
        (
            {"amount_cents": 0, "reserve_cents": 0},
            "payload.amount_cents: greater_than_equal",
        ),
        (
            {"amount_cents": 347.0, "reserve_cents": 0},
            "payload.amount_cents: int_type",
        ),
        (
            {"amount_cents": "34700", "reserve_cents": 0},
            "payload.amount_cents: int_type",
        ),
        (
            {"amount_cents": -100, "reserve_cents": 0},
            "payload.amount_cents: greater_than_equal",
        ),
        (
            {"amount_cents": 10**12 + 1, "reserve_cents": 0},
            "payload.amount_cents: less_than_equal",
        ),
        (
            {"amount_cents": 100, "reserve_cents": -1},
            "payload.reserve_cents: greater_than_equal",
        ),
        (
            {"amount_cents": 100, "reserve_cents": 25.0},
            "payload.reserve_cents: int_type",
        ),
        (
            {"amount_cents": True, "reserve_cents": 0},
            "payload.amount_cents: int_type",
        ),
    ],
)
def test_bill_assessment_refuses_amounts_that_are_not_valid(
    world: World,
    fresh: Books,
    unit_id: UUID,
    amounts: dict[str, Any],
    detail: str,
) -> None:
    """`reserve_cents` above `amount_cents`, an amount of 0, a float, a
    string and anything else that is not a whole number of cents in range end
    `rejected_invalid / validation_error`, 422 over HTTP, and bill nothing."""
    payload = {**bill_payload(unit_id), **amounts}
    before = _state(fresh.association_id)
    outcome = run_command("bill_assessment", payload, world.admin)
    assert (outcome.outcome, outcome.error_code, outcome.detail) == (
        "rejected_invalid",
        "validation_error",
        detail,
    )
    response = post_command(world.client("admin"), "bill_assessment", payload)
    assert response.status_code == 422, response.content
    body = response.json()
    assert (body["outcome"], body["error_code"], body["detail"]) == (
        "rejected_invalid",
        "validation_error",
        detail,
    )
    set_company(world.company.id)
    assert _state(fresh.association_id) == before
    assert not OwnerCharge.objects.filter(unit_id=unit_id).exists()


@pytest.mark.django_db
def test_reserve_share_may_equal_the_amount_and_not_exceed_it(
    world: World, fresh: Books, unit_id: UUID
) -> None:
    """`reserve_cents` equal to `amount_cents` is billed; one cent more is
    refused."""
    bill(world.admin, unit_id, "2025-03", "2025-03-01", 100, 100)
    outcome = run_command(
        "bill_assessment",
        bill_payload(unit_id, "2025-04", "2025-04-01", 100, 101),
        world.admin,
    )
    assert outcome.error_code == "validation_error"
    assert OwnerCharge.objects.filter(unit_id=unit_id).count() == 1


@pytest.mark.django_db
@pytest.mark.parametrize("period_label", ["2025-01", "2025-Q1", "2025"])
def test_period_label_takes_each_of_its_three_forms(
    world: World, fresh: Books, unit_id: UUID, period_label: str
) -> None:
    """A month, a quarter and a year are each accepted as a period label,
    stored as written and used in the entry's memo."""
    result = bill(world.admin, unit_id, period_label, "2025-01-01", 34_700, 8_675)
    charge = OwnerCharge.objects.get(pk=result["charge_id"])
    assert charge.period_label == period_label
    assert JournalEntry.objects.get(pk=result["entry_id"]).memo == (
        f"Assessment {period_label}"
    )


@pytest.mark.django_db
def test_the_first_and_last_month_and_quarter_are_period_labels(
    world: World, fresh: Books, unit_id: UUID
) -> None:
    """The ends of each range are accepted: months 01 and 12, quarters Q1
    and Q4, and a label is stripped of surrounding whitespace first."""
    for label in ("2025-12", "2025-Q4", "0000", "9999-Q1", "  2026-01 "):
        result = bill(world.admin, unit_id, label, "2025-01-01", 100, 0)
        stored = OwnerCharge.objects.get(pk=result["charge_id"]).period_label
        assert stored == label.strip()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "period_label",
    [
        "2025-13",
        "2025-Q5",
        "25-01",
        "",
        "2025-00",
        "2025-Q0",
        "2025-1",
        "2025-",
        "2025-q1",
        "20250",
        "2025-01-01",
        "2025-Q1-01",
        "2025Q1",
        "x2025",
    ],
)
def test_period_label_of_any_other_form_is_a_validation_error(
    world: World, fresh: Books, unit_id: UUID, period_label: str
) -> None:
    """Anything that is not a year, a year and a month, or a year and a
    quarter ends `rejected_invalid / validation_error` and bills nothing."""
    payload = bill_payload(unit_id, period_label)
    outcome = run_command("bill_assessment", payload, world.admin)
    assert (outcome.outcome, outcome.error_code, outcome.detail) == (
        "rejected_invalid",
        "validation_error",
        "payload.period_label: string_pattern_mismatch",
    )
    response = post_command(world.client("admin"), "bill_assessment", payload)
    assert (response.status_code, response.json()["error_code"]) == (
        422,
        "validation_error",
    )
    set_company(world.company.id)
    assert not OwnerCharge.objects.filter(unit_id=unit_id).exists()
    assert not JournalEntry.objects.filter(association_id=fresh.association_id).exists()


# --- L3-3: a ledger and a visible unit ----------------------------------------


@pytest.mark.django_db
def test_owner_commands_need_a_ledger_and_a_unit_of_the_company(
    world: World, two_companies: TwoCompanies
) -> None:
    """A unit of an association without a ledger ends `not_set_up`, 409 over
    HTTP. A unit of another company and a unit that does not exist end
    `not_found`, 404. Nothing is written but the audit entries."""
    no_ledger = world.fresh_unit(new_association(world.admin))
    # A second association with no ledger, made here: the fixture's second
    # association has had a ledger since M1 child 4.
    second_association = new_association(world.admin)
    second_no_ledger = world.fresh_unit(second_association)
    assert not Fund.objects.filter(association_id=second_association).exists()
    before = _state(world.association_id)
    for unit in (no_ledger, second_no_ledger):
        _refused(world, "bill_assessment", bill_payload(unit), "not_set_up", 409)
        _refused(
            world, "record_owner_payment", payment_payload(unit), "not_set_up", 409
        )
    for unit in (two_companies.b.unit_ids[0], UUID(MISSING)):
        _refused(world, "bill_assessment", bill_payload(unit), "not_found", 404)
        _refused(world, "record_owner_payment", payment_payload(unit), "not_found", 404)
    assert _state(world.association_id) == before
    assert not OwnerCharge.objects.filter(unit_id=no_ledger).exists()
    assert not OwnerPayment.objects.filter(unit_id=no_ledger).exists()
    # The audit entry of a call for a unit without a ledger still names the
    # unit's association.
    outcome = run_command("bill_assessment", bill_payload(no_ledger), world.admin)
    assert audit_entry_of(outcome).association_id is not None


# --- L3-4: a payment equal to one open charge ---------------------------------


@pytest.mark.django_db
def test_payment_equal_to_one_open_charge_settles_it(
    world: World, fresh: Books, unit_id: UUID
) -> None:
    """A payment equal to one open charge credits the receivable for the
    full amount, and leaves the charge with nothing open and the payment
    with nothing unapplied."""
    charge = bill(world.admin, unit_id, "2025-03", "2025-03-01", 34_700, 8_675)
    response = post_command(
        world.client("accountant"),
        "record_owner_payment",
        payment_payload(unit_id, "2025-03-05", 34_700, "check", "  Check 2044 "),
    )

    assert response.status_code == 200, response.content
    result = response.json()["result"]
    set_company(world.company.id)
    assert set(result) == {"payment_id", "entry_id", "applied_cents", "prepaid_cents"}
    assert (result["applied_cents"], result["prepaid_cents"]) == (34_700, 0)
    entry = JournalEntry.objects.get(pk=result["entry_id"])
    assert (entry.kind, entry.memo, entry.entry_date, entry.line_count) == (
        "owner_payment",
        "Payment received",
        datetime.date(2025, 3, 5),
        2,
    )
    assert document_lines(entry.id) == [
        (1, "operating_cash", "operating", 34_700, None, None),
        (2, "assessments_receivable", "operating", -34_700, unit_id, None),
    ]
    payment = OwnerPayment.objects.get(pk=result["payment_id"])
    assert (
        payment.unit_id,
        payment.received_date,
        payment.amount_cents,
        payment.method,
        payment.reference,
        payment.entry_id,
    ) == (unit_id, entry.entry_date, 34_700, "check", "Check 2044", entry.id)
    assert applications_of(unit_id) == [
        (
            UUID(charge["charge_id"]),
            payment.id,
            34_700,
            datetime.date(2025, 3, 5),
            entry.id,
        )
    ]
    assert open_cents(UUID(charge["charge_id"])) == 0
    assert unapplied_cents(payment.id) == 0
    assert unit_balances(fresh, unit_id, "2025-03-04") == (34_700, 0)
    assert unit_balances(fresh, unit_id, "2025-03-05") == (0, 0)
    # No prepaid_application entry: the receipt entry records it all.
    assert entries_of(fresh.association_id, "prepaid_application") == []


# --- L3-5: oldest first -------------------------------------------------------


@pytest.mark.django_db
def test_payment_oldest_first(world: World, fresh: Books, unit_id: UUID) -> None:
    """protects=a payment settles the oldest charge first;
    fails_when=the newer charge is reduced before the older is settled;
    no_claim=due dates differ; equal due dates are settled in ascending `id`
    order, tested separately with ids written by the test.
    """
    # Billed newest first, so the order of billing and of ids is not the
    # order of due dates.
    newer = UUID(bill(world.admin, unit_id, "2025-03", "2025-03-01", 100)["charge_id"])
    older = UUID(bill(world.admin, unit_id, "2025-02", "2025-02-01", 100)["charge_id"])
    assert newer < older

    result = pay(world.admin, unit_id, "2025-03-10", 150)

    assert (result["applied_cents"], result["prepaid_cents"]) == (150, 0)
    assert open_cents(older) == 0
    assert open_cents(newer) == 50
    payment_id, entry_id = UUID(result["payment_id"]), UUID(result["entry_id"])
    assert applications_of(unit_id) == [
        (older, payment_id, 100, datetime.date(2025, 3, 10), entry_id),
        (newer, payment_id, 50, datetime.date(2025, 3, 10), entry_id),
    ]
    assert document_lines(entry_id) == [
        (1, "operating_cash", "operating", 150, None, None),
        (2, "assessments_receivable", "operating", -150, unit_id, None),
    ]
    assert unit_balances(fresh, unit_id, "2025-03-10") == (50, 0)

    # The next payment finishes the newer charge and the rest is prepaid.
    result = pay(world.admin, unit_id, "2025-03-20", 80)
    assert (result["applied_cents"], result["prepaid_cents"]) == (50, 30)
    assert open_cents(newer) == 0
    assert unit_balances(fresh, unit_id, "2025-03-20") == (0, 30)


@pytest.mark.django_db
def test_equal_dates_are_settled_in_ascending_id_order(
    world: World, fresh: Books, unit_id: UUID
) -> None:
    """Two charges due on one day are settled in ascending `id` order, and
    two payments received on one day are used in ascending `id` order,
    whichever row was written first. The ids are written by the test."""
    large = UUID("ffffffff-0000-7000-8000-000000000001")
    small = UUID("00000000-0000-7000-8000-000000000001")
    # The row with the larger id is written first.
    raw_charge(fresh, unit_id, "2025-03-01", 100, id=large)
    raw_charge(fresh, unit_id, "2025-03-01", 100, id=small)
    check_constraints_now()

    result = pay(world.admin, unit_id, "2025-03-05", 150)
    assert [
        (charge_id, cents) for charge_id, _, cents, _, _ in applications_of(unit_id)
    ] == [(small, 100), (large, 50)]
    assert (open_cents(small), open_cents(large)) == (0, 50)
    assert result["applied_cents"] == 150

    other_unit = world.fresh_unit(fresh.association_id)
    raw_payment(fresh, other_unit, "2025-03-01", 100, id=large)
    raw_payment(fresh, other_unit, "2025-03-01", 100, id=small)
    check_constraints_now()
    result = bill(world.admin, other_unit, "2025-03", "2025-03-10", 150)
    assert [
        (payment_id, cents)
        for _, payment_id, cents, _, _ in applications_of(other_unit)
    ] == [(small, 100), (large, 50)]
    assert (unapplied_cents(small), unapplied_cents(large)) == (0, 50)
    assert result["applied_cents"] == 150


# --- L3-6 to L3-9: prepayments ------------------------------------------------


@pytest.mark.django_db
def test_payment_with_no_open_charge_is_prepaid_until_a_charge_is_billed(
    world: World, fresh: Books, unit_id: UUID
) -> None:
    """A payment with no open charge credits prepaid for the full amount. A
    later bill for that unit, due after the payment, debits prepaid and
    credits the receivable in its own entry, and reports `applied_cents`."""
    paid = pay(world.admin, unit_id, "2025-02-20", 34_700)
    assert (paid["applied_cents"], paid["prepaid_cents"]) == (0, 34_700)
    payment_id = UUID(paid["payment_id"])
    assert document_lines(UUID(paid["entry_id"])) == [
        (1, "operating_cash", "operating", 34_700, None, None),
        (2, "prepaid_assessments", "operating", -34_700, unit_id, None),
    ]
    assert applications_of(unit_id) == []
    assert unapplied_cents(payment_id) == 34_700
    assert unit_balances(fresh, unit_id, "2025-02-20") == (0, 34_700)

    response = post_command(
        world.client("admin"),
        "bill_assessment",
        bill_payload(unit_id, "2025-03", "2025-03-01", 34_700, 8_675),
    )
    assert response.status_code == 200, response.content
    billed = response.json()["result"]
    set_company(world.company.id)
    assert billed["applied_cents"] == 34_700
    entry_id = UUID(billed["entry_id"])
    assert document_lines(entry_id) == [
        (1, "assessments_receivable", "operating", 34_700, unit_id, None),
        (2, "operating_assessment_revenue", "operating", -26_025, None, None),
        (3, "due_to_reserve", "operating", -8_675, None, None),
        (4, "due_from_operating", "reserve", 8_675, None, None),
        (5, "reserve_assessment_revenue", "reserve", -8_675, None, None),
        (6, "prepaid_assessments", "operating", 34_700, unit_id, None),
        (7, "assessments_receivable", "operating", -34_700, unit_id, None),
    ]
    assert applications_of(unit_id) == [
        (
            UUID(billed["charge_id"]),
            payment_id,
            34_700,
            datetime.date(2025, 3, 1),
            entry_id,
        )
    ]
    assert entries_of(fresh.association_id, "prepaid_application") == []
    assert open_cents(UUID(billed["charge_id"])) == 0
    assert unapplied_cents(payment_id) == 0
    assert unit_balances(fresh, unit_id, "2025-02-28") == (0, 34_700)
    assert unit_balances(fresh, unit_id, "2025-03-01") == (0, 0)


@pytest.mark.django_db
def test_prepayment_becomes_prepaid_until_due(
    world: World, fresh: Books, unit_id: UUID
) -> None:
    """protects=money received early is a liability until the charge is due;
    fails_when=the receivable goes below zero on any date, or prepaid is not
    cleared on the due date;
    no_claim=one unit.
    """
    charge_id = UUID(
        bill(world.admin, unit_id, "2025-02", "2025-02-01", 34_700, 8_675)["charge_id"]
    )
    result = pay(world.admin, unit_id, "2025-01-22", 34_700)

    # The receipt entry credits prepaid, not the receivable.
    assert (result["applied_cents"], result["prepaid_cents"]) == (34_700, 0)
    receipt_id, payment_id = UUID(result["entry_id"]), UUID(result["payment_id"])
    assert document_lines(receipt_id) == [
        (1, "operating_cash", "operating", 34_700, None, None),
        (2, "prepaid_assessments", "operating", -34_700, unit_id, None),
    ]
    # A prepaid_application entry dated the due date moves it to the
    # receivable.
    (application_entry,) = entries_of(fresh.association_id, "prepaid_application")
    assert (
        application_entry.entry_date,
        application_entry.memo,
        application_entry.line_count,
        application_entry.period_id,
    ) == (
        datetime.date(2025, 2, 1),
        "Prepaid applied",
        2,
        fresh.periods["2025-02"].id,
    )
    assert document_lines(application_entry.id) == [
        (1, "prepaid_assessments", "operating", 34_700, unit_id, None),
        (2, "assessments_receivable", "operating", -34_700, unit_id, None),
    ]
    assert applications_of(unit_id) == [
        (charge_id, payment_id, 34_700, datetime.date(2025, 2, 1), application_entry.id)
    ]
    assert (open_cents(charge_id), unapplied_cents(payment_id)) == (0, 0)

    # The day before the due date: a prepaid balance and no receivable. On
    # the due date: neither.
    assert unit_balances(fresh, unit_id, "2025-01-21") == (0, 0)
    assert unit_balances(fresh, unit_id, "2025-01-22") == (0, 34_700)
    assert unit_balances(fresh, unit_id, "2025-01-31") == (0, 34_700)
    assert unit_balances(fresh, unit_id, "2025-02-01") == (0, 0)
    # On no date is the receivable, or the prepaid balance, below zero.
    date = datetime.date(2025, 1, 1)
    while date <= datetime.date(2025, 2, 28):
        receivable, prepaid = unit_balances(fresh, unit_id, date.isoformat())
        assert receivable >= 0 and prepaid >= 0, date
        date += datetime.timedelta(days=1)


@pytest.mark.django_db
def test_charge_billed_late_takes_prepaid_on_the_day_the_payment_arrived(
    world: World, fresh: Books, unit_id: UUID
) -> None:
    """A charge billed with a due date before a payment that is already
    sitting in prepaid posts a `prepaid_application` entry dated the
    payment's `received_date`, and the assessment entry carries no prepaid
    lines."""
    paid = pay(world.admin, unit_id, "2025-03-20", 34_700)
    billed = bill(world.admin, unit_id, "2025-03", "2025-03-05", 34_700, 8_675)

    assert billed["applied_cents"] == 34_700
    assert len(document_lines(UUID(billed["entry_id"]))) == 5
    assert JournalEntry.objects.get(pk=billed["entry_id"]).entry_date == (
        datetime.date(2025, 3, 5)
    )
    (application_entry,) = entries_of(fresh.association_id, "prepaid_application")
    assert application_entry.entry_date == datetime.date(2025, 3, 20)
    assert application_entry.command_name == "bill_assessment"
    assert document_lines(application_entry.id) == [
        (1, "prepaid_assessments", "operating", 34_700, unit_id, None),
        (2, "assessments_receivable", "operating", -34_700, unit_id, None),
    ]
    assert applications_of(unit_id) == [
        (
            UUID(billed["charge_id"]),
            UUID(paid["payment_id"]),
            34_700,
            datetime.date(2025, 3, 20),
            application_entry.id,
        )
    ]
    # Owed from the due date until the money arrived.
    assert unit_balances(fresh, unit_id, "2025-03-04") == (0, 0)
    assert unit_balances(fresh, unit_id, "2025-03-05") == (34_700, 0)
    assert unit_balances(fresh, unit_id, "2025-03-19") == (34_700, 0)
    assert unit_balances(fresh, unit_id, "2025-03-20") == (0, 0)


@pytest.mark.django_db
def test_overpayment_leaves_the_excess_in_prepaid(
    world: World, fresh: Books, unit_id: UUID
) -> None:
    """An overpayment settles what is open and leaves the excess in prepaid,
    and `prepaid_cents` in the result equals it."""
    bill(world.admin, unit_id, "2025-03", "2025-03-01", 34_700, 8_675)
    result = pay(world.admin, unit_id, "2025-03-05", 50_000)

    assert (result["applied_cents"], result["prepaid_cents"]) == (34_700, 15_300)
    assert document_lines(UUID(result["entry_id"])) == [
        (1, "operating_cash", "operating", 50_000, None, None),
        (2, "assessments_receivable", "operating", -34_700, unit_id, None),
        (3, "prepaid_assessments", "operating", -15_300, unit_id, None),
    ]
    assert unapplied_cents(UUID(result["payment_id"])) == 15_300
    assert unit_balances(fresh, unit_id, "2025-03-05") == (0, 15_300)
    assert unit_balances(fresh, unit_id, "2025-12-31") == (0, 15_300)


@pytest.mark.django_db
def test_one_payment_across_charges_already_due_and_due_later(
    world: World, fresh: Books, unit_id: UUID
) -> None:
    """A payment that covers a charge already due and charges due later
    credits the receivable for the first and prepaid for the rest, and posts
    one `prepaid_application` entry per later due date."""
    charges = [
        UUID(bill(world.admin, unit_id, label, due, 100)["charge_id"])
        for label, due in (
            ("2025-01", "2025-01-01"),
            ("2025-02", "2025-02-01"),
            ("2025-03", "2025-03-01"),
        )
    ]
    result = pay(world.admin, unit_id, "2025-01-15", 260)

    assert (result["applied_cents"], result["prepaid_cents"]) == (260, 0)
    receipt_id, payment_id = UUID(result["entry_id"]), UUID(result["payment_id"])
    assert document_lines(receipt_id) == [
        (1, "operating_cash", "operating", 260, None, None),
        (2, "assessments_receivable", "operating", -100, unit_id, None),
        (3, "prepaid_assessments", "operating", -160, unit_id, None),
    ]
    february, march = entries_of(fresh.association_id, "prepaid_application")
    assert (february.entry_date, march.entry_date) == (
        datetime.date(2025, 2, 1),
        datetime.date(2025, 3, 1),
    )
    assert [line[3] for line in document_lines(february.id)] == [100, -100]
    assert [line[3] for line in document_lines(march.id)] == [60, -60]
    assert applications_of(unit_id) == [
        (charges[0], payment_id, 100, datetime.date(2025, 1, 15), receipt_id),
        (charges[1], payment_id, 100, datetime.date(2025, 2, 1), february.id),
        (charges[2], payment_id, 60, datetime.date(2025, 3, 1), march.id),
    ]
    assert [open_cents(charge_id) for charge_id in charges] == [0, 0, 40]
    assert unit_balances(fresh, unit_id, "2025-01-15") == (0, 160)
    assert unit_balances(fresh, unit_id, "2025-02-01") == (0, 60)
    assert unit_balances(fresh, unit_id, "2025-03-01") == (40, 0)
    for entry in (february, march):
        assert entry.command_name == "record_owner_payment"


@pytest.mark.django_db
def test_one_bill_takes_payments_from_both_sides_of_its_due_date(
    world: World, fresh: Books, unit_id: UUID
) -> None:
    """A charge billed over several unapplied payments takes those received
    on or before its due date in its own entry, as one pair of lines for
    their total, and posts one `prepaid_application` entry per later
    received date, however many payments arrived that day."""
    payments = [
        UUID(pay(world.admin, unit_id, received, cents)["payment_id"])
        for received, cents in (
            ("2025-03-25", 30),
            ("2025-03-02", 100),
            ("2025-03-10", 50),
            ("2025-03-25", 40),
            ("2025-03-18", 20),
            ("2025-03-30", 500),
        )
    ]
    billed = bill(world.admin, unit_id, "2025-03", "2025-03-10", 300, 75)

    assert billed["applied_cents"] == 300
    entry_id, charge_id = UUID(billed["entry_id"]), UUID(billed["charge_id"])
    assert document_lines(entry_id) == [
        (1, "assessments_receivable", "operating", 300, unit_id, None),
        (2, "operating_assessment_revenue", "operating", -225, None, None),
        (3, "due_to_reserve", "operating", -75, None, None),
        (4, "due_from_operating", "reserve", 75, None, None),
        (5, "reserve_assessment_revenue", "reserve", -75, None, None),
        (6, "prepaid_assessments", "operating", 150, unit_id, None),
        (7, "assessments_receivable", "operating", -150, unit_id, None),
    ]
    later = entries_of(fresh.association_id, "prepaid_application")
    assert [
        (entry.entry_date.isoformat(), [line[3] for line in document_lines(entry.id)])
        for entry in later
    ] == [
        ("2025-03-18", [20, -20]),
        ("2025-03-25", [70, -70]),
        ("2025-03-30", [60, -60]),
    ]
    # Oldest received first; the two of March 25 in the order of their ids.
    assert applications_of(unit_id) == [
        (charge_id, payments[1], 100, datetime.date(2025, 3, 10), entry_id),
        (charge_id, payments[2], 50, datetime.date(2025, 3, 10), entry_id),
        (charge_id, payments[4], 20, datetime.date(2025, 3, 18), later[0].id),
        (charge_id, payments[0], 30, datetime.date(2025, 3, 25), later[1].id),
        (charge_id, payments[3], 40, datetime.date(2025, 3, 25), later[1].id),
        (charge_id, payments[5], 60, datetime.date(2025, 3, 30), later[2].id),
    ]
    assert unapplied_cents(payments[5]) == 440
    assert unit_balances(fresh, unit_id, "2025-03-09") == (0, 100)
    assert unit_balances(fresh, unit_id, "2025-03-10") == (150, 0)
    assert unit_balances(fresh, unit_id, "2025-03-24") == (130, 0)
    assert unit_balances(fresh, unit_id, "2025-03-25") == (60, 0)
    assert unit_balances(fresh, unit_id, "2025-03-30") == (0, 440)


# --- L3-9a: out of order ------------------------------------------------------


@pytest.mark.django_db
def test_out_of_order_billing_keeps_applications(
    world: World, fresh: Books, unit_id: UUID
) -> None:
    """protects=a payment already applied is never moved, and the books
    still tie;
    fails_when=an application changes after a later command, a balance goes
    below zero, or a check reports a problem;
    no_claim=one unit, one sequence.
    """
    association_id = fresh.association_id
    february = UUID(
        bill(world.admin, unit_id, "2025-02", "2025-02-10", 100)["charge_id"]
    )
    first = pay(world.admin, unit_id, "2025-01-15", 100)
    assert (first["applied_cents"], first["prepaid_cents"]) == (100, 0)
    first_application = applications_of(unit_id)
    assert [row[:4] for row in first_application] == [
        (february, UUID(first["payment_id"]), 100, datetime.date(2025, 2, 10))
    ]

    # January is billed afterwards. Its charge stays open: the payment that
    # could have settled it is already applied to February.
    january = bill(world.admin, unit_id, "2025-01", "2025-01-01", 100)
    assert january["applied_cents"] == 0
    january_id = UUID(january["charge_id"])
    assert applications_of(unit_id) == first_application
    assert (open_cents(january_id), open_cents(february)) == (100, 0)
    assert len(document_lines(UUID(january["entry_id"]))) == 2

    # A receivable and a prepaid balance on the same date, and both sound.
    assert unit_balances(fresh, unit_id, "2025-01-31") == (100, 100)
    assert unit_balances(fresh, unit_id, "2025-02-09") == (100, 100)
    assert unit_balances(fresh, unit_id, "2025-02-10") == (100, 0)
    for as_of in ("2025-01-31", "2025-02-09", "2025-02-10", "2025-02-28"):
        assert problems(association_id, as_of) == no_problems(), as_of

    # A second payment settles January, and the first application is still
    # what it was.
    second = pay(world.admin, unit_id, "2025-02-20", 100)
    assert (second["applied_cents"], second["prepaid_cents"]) == (100, 0)
    assert applications_of(unit_id) == [
        *first_application,
        (
            january_id,
            UUID(second["payment_id"]),
            100,
            datetime.date(2025, 2, 20),
            UUID(second["entry_id"]),
        ),
    ]
    assert (open_cents(january_id), open_cents(february)) == (0, 0)
    assert unit_balances(fresh, unit_id, "2025-02-19") == (100, 0)
    assert unit_balances(fresh, unit_id, "2025-02-20") == (0, 0)

    date = datetime.date(2025, 1, 1)
    while date <= datetime.date(2025, 2, 28):
        receivable, prepaid = unit_balances(fresh, unit_id, date.isoformat())
        assert receivable >= 0 and prepaid >= 0, date
        assert problems(association_id, date) == no_problems(), date
        date += datetime.timedelta(days=1)


# --- A month with no period, and a closed month -------------------------------


@pytest.mark.django_db
def test_an_entry_in_a_missing_or_closed_month_ends_the_whole_command(
    world: World, fresh: Books, unit_id: UUID
) -> None:
    """If any entry a command must post is dated in a month that has no
    period or is closed, the call ends `no_period` or `period_closed` and
    nothing of it is kept, the entries it had already posted included."""
    vendor_id = world.company.vendor_id
    # A charge due April 1 and a payment received April 15, then April is
    # closed. February is closed and empty.
    bill(world.admin, unit_id, "2025-04", "2025-04-01", 100)
    other_unit = world.fresh_unit(fresh.association_id)
    pay(world.admin, other_unit, "2025-04-15", 100)
    close_period(fresh.periods["2025-04"].id)
    close_period(fresh.periods["2025-02"].id)
    before = _state(fresh.association_id)

    refusals: list[tuple[str, dict[str, Any], str]] = [
        # The command's own entry.
        (
            "bill_assessment",
            bill_payload(unit_id, "2026-01", "2026-01-01"),
            "no_period",
        ),
        (
            "bill_assessment",
            bill_payload(unit_id, "2024-12", "2024-12-31"),
            "no_period",
        ),
        ("record_owner_payment", payment_payload(unit_id, "2024-12-31"), "no_period"),
        (
            "record_vendor_invoice",
            invoice_payload(fresh, vendor_id, invoice_date="2026-01-01"),
            "no_period",
        ),
        (
            "bill_assessment",
            bill_payload(unit_id, "2025-02", "2025-02-10"),
            "period_closed",
        ),
        (
            "record_owner_payment",
            payment_payload(unit_id, "2025-02-10"),
            "period_closed",
        ),
        (
            "record_vendor_invoice",
            invoice_payload(fresh, vendor_id, invoice_date="2025-02-10"),
            "period_closed",
        ),
        # The receipt is dated in March, which is open; the application to
        # the April charge is dated April 1, which is closed.
        (
            "record_owner_payment",
            payment_payload(unit_id, "2025-03-20", 100),
            "period_closed",
        ),
        # The charge is due in March; the payment that settles it arrived
        # on April 15.
        (
            "bill_assessment",
            bill_payload(other_unit, "2025-03", "2025-03-10", 100),
            "period_closed",
        ),
    ]
    for name, payload, code in refusals:
        _refused(world, name, payload, code, 409)
        assert _state(fresh.association_id) == before, (name, code)

    # The same two calls dated so that nothing falls in a closed month post.
    pay(world.admin, unit_id, "2025-05-02", 100)
    bill(world.admin, other_unit, "2025-05", "2025-05-10", 100)
    assert open_cents(OwnerCharge.objects.get(unit_id=unit_id).id) == 0


# --- L3-10: vendor invoices ---------------------------------------------------


@pytest.mark.django_db
def test_vendor_invoice_credits_the_payable_of_the_expense_accounts_fund(
    world: World, fresh: Books
) -> None:
    """An invoice coded to `expense_landscaping` debits that account and
    credits `operating_payable` for the vendor; one coded to
    `expense_roofing` debits it and credits `reserve_payable`. Each entry
    balances inside one fund."""
    vendor_id = world.company.vendor_id
    payload = invoice_payload(
        fresh,
        vendor_id,
        "expense_landscaping",
        "2025-03-15",
        61_250,
        invoice_number="  LS-2025-031 ",
    )
    payload["description"] = "March mowing and edging"
    response = post_command(world.client("manager"), "record_vendor_invoice", payload)

    assert response.status_code == 200, response.content
    result = response.json()["result"]
    set_company(world.company.id)
    assert set(result) == {"bill_id", "entry_id"}
    entry = JournalEntry.objects.get(pk=result["entry_id"])
    assert (entry.kind, entry.memo, entry.entry_date, entry.line_count) == (
        "vendor_invoice",
        "Invoice LS-2025-031",
        datetime.date(2025, 3, 15),
        2,
    )
    assert document_lines(entry.id) == [
        (1, "expense_landscaping", "operating", 61_250, None, None),
        (2, "operating_payable", "operating", -61_250, None, vendor_id),
    ]
    bill_row = VendorBill.objects.get(pk=result["bill_id"])
    assert (
        bill_row.association_id,
        bill_row.vendor_id,
        bill_row.invoice_number,
        bill_row.invoice_date,
        bill_row.amount_cents,
        bill_row.expense_account_id,
        bill_row.description,
        bill_row.entry_id,
    ) == (
        fresh.association_id,
        vendor_id,
        "LS-2025-031",
        entry.entry_date,
        61_250,
        fresh.accounts["expense_landscaping"].id,
        "March mowing and edging",
        entry.id,
    )

    roofer = new_vendor(world.admin, "roofing")
    reserve = invoice(
        world.admin, fresh, roofer, "expense_roofing", "2025-03-20", 900_000
    )
    assert document_lines(UUID(reserve["entry_id"])) == [
        (1, "expense_roofing", "reserve", 900_000, None, None),
        (2, "reserve_payable", "reserve", -900_000, None, roofer),
    ]
    # Every one of the thirteen expense accounts, bank fees among them since
    # M1 child 7, goes to its own fund's payable account.
    for role, account in fresh.accounts.items():
        if account.type != "expense":
            continue
        result = invoice(world.admin, fresh, vendor_id, role, "2025-04-01", 1)
        debit, credit = document_lines(UUID(result["entry_id"]))
        assert debit[1:4] == (role, debit[2], 1)
        assert credit[1] == f"{debit[2]}_payable" and credit[2] == debit[2]
        assert credit[3:] == (-1, None, vendor_id)
    balances = account_balances(fresh.association_id, day("2025-12-31"))
    assert balances[fresh.accounts["operating_payable"].id] == -61_250 - 10
    assert balances[fresh.accounts["reserve_payable"].id] == -900_000 - 3


# --- L3-11: what record_vendor_invoice refuses --------------------------------


@pytest.mark.django_db
def test_vendor_invoice_refusals(world: World, fresh: Books) -> None:
    """The four error cases end with their codes, 409 over HTTP, and change
    nothing; an unknown id ends `not_found`. The same invoice number from a
    different vendor is accepted."""
    vendor_id = world.company.vendor_id
    other_books = new_books(world.admin)
    no_ledger = new_association(world.admin)
    inactive = new_vendor(world.admin)
    executed(
        "update_vendor", {"vendor_id": str(inactive), "is_active": False}, world.admin
    )
    posted = invoice_payload(fresh, vendor_id, invoice_number="INV-1001")
    executed("record_vendor_invoice", posted, world.admin)
    before = _state(fresh.association_id), _state(other_books.association_id)

    refusals: list[tuple[dict[str, Any], str]] = [
        # The account is another association's, or the association has no
        # ledger and so no account of its own.
        (
            invoice_payload(
                fresh,
                vendor_id,
                expense_account_id=other_books.account_id("expense_landscaping"),
            ),
            "wrong_association",
        ),
        (
            invoice_payload(fresh, vendor_id, association_id=no_ledger),
            "wrong_association",
        ),
        (
            invoice_payload(fresh, vendor_id, role="operating_cash"),
            "not_expense_account",
        ),
        (
            invoice_payload(fresh, vendor_id, role="operating_payable"),
            "not_expense_account",
        ),
        (
            invoice_payload(fresh, vendor_id, role="reserve_assessment_revenue"),
            "not_expense_account",
        ),
        (invoice_payload(fresh, inactive), "vendor_inactive"),
        # The same number again, with every other field changed, and in
        # another association of the company.
        (posted, "duplicate"),
        (
            invoice_payload(
                fresh,
                vendor_id,
                "expense_pool",
                "2025-06-01",
                1,
                invoice_number="INV-1001",
            ),
            "duplicate",
        ),
        (
            invoice_payload(other_books, vendor_id, invoice_number="INV-1001"),
            "duplicate",
        ),
    ]
    for payload, code in refusals:
        _refused(world, "record_vendor_invoice", payload, code, 409)
        assert (
            _state(fresh.association_id),
            _state(other_books.association_id),
        ) == before, code
    for field in ("association_id", "vendor_id", "expense_account_id"):
        _refused(
            world,
            "record_vendor_invoice",
            {**invoice_payload(fresh, vendor_id), field: MISSING},
            "not_found",
            404,
        )
    assert (
        _state(fresh.association_id),
        _state(other_books.association_id),
    ) == before

    # The same number from a different vendor is another invoice.
    other_vendor = new_vendor(world.admin)
    executed(
        "record_vendor_invoice",
        invoice_payload(fresh, other_vendor, invoice_number="INV-1001"),
        world.admin,
    )
    assert VendorBill.objects.filter(invoice_number="INV-1001").count() == 2
    # A vendor made active again can be invoiced.
    executed(
        "update_vendor", {"vendor_id": str(inactive), "is_active": True}, world.admin
    )
    executed("record_vendor_invoice", invoice_payload(fresh, inactive), world.admin)


@pytest.mark.django_db
def test_invoice_number_is_1_to_100_characters(world: World, fresh: Books) -> None:
    """An invoice number of 100 characters is accepted and gives a memo of
    108; 101 characters and none are refused as `validation_error`."""
    vendor_id = world.company.vendor_id
    longest = "N" * 100
    result = executed(
        "record_vendor_invoice",
        invoice_payload(fresh, vendor_id, invoice_number=longest),
        world.admin,
    )
    assert VendorBill.objects.get(pk=result["bill_id"]).invoice_number == longest
    memo = JournalEntry.objects.get(pk=result["entry_id"]).memo
    assert memo == f"Invoice {longest}" and len(memo) == 108
    one = executed(
        "record_vendor_invoice",
        invoice_payload(fresh, vendor_id, invoice_number="7"),
        world.admin,
    )
    assert JournalEntry.objects.get(pk=one["entry_id"]).memo == "Invoice 7"

    before = _state(fresh.association_id)
    for number, detail in (
        ("N" * 101, "payload.invoice_number: string_too_long"),
        ("", "payload.invoice_number: string_too_short"),
        ("   ", "payload.invoice_number: string_too_short"),
    ):
        payload = invoice_payload(fresh, vendor_id)
        payload["invoice_number"] = number
        outcome = run_command("record_vendor_invoice", payload, world.admin)
        assert (outcome.outcome, outcome.error_code, outcome.detail) == (
            "rejected_invalid",
            "validation_error",
            detail,
        )
        response = post_command(world.client("admin"), "record_vendor_invoice", payload)
        assert response.status_code == 422
        assert response.json()["detail"] == detail
        set_company(world.company.id)
    assert _state(fresh.association_id) == before


@pytest.mark.django_db
def test_invalid_document_payloads_are_422_and_audited(
    world: World, fresh: Books, unit_id: UUID
) -> None:
    """A payload the types refuse answers 422 `validation_error` over HTTP,
    writes one audit entry and nothing else."""
    vendor_id = world.company.vendor_id
    no_method = payment_payload(unit_id)
    del no_method["method"]
    cases: list[tuple[str, dict[str, Any], str]] = [
        (
            "record_owner_payment",
            payment_payload(unit_id, method="cash"),
            "payload.method: literal_error",
        ),
        ("record_owner_payment", no_method, "payload.method: missing"),
        (
            "record_owner_payment",
            payment_payload(unit_id, amount_cents=0),
            "payload.amount_cents: greater_than_equal",
        ),
        (
            "record_owner_payment",
            payment_payload(unit_id, amount_cents=347.5),
            "payload.amount_cents: int_type",
        ),
        (
            "record_owner_payment",
            payment_payload(unit_id, amount_cents="100"),
            "payload.amount_cents: int_type",
        ),
        (
            "record_owner_payment",
            payment_payload(unit_id, reference=""),
            "payload.reference: string_too_short",
        ),
        (
            "record_owner_payment",
            payment_payload(unit_id, reference="r" * 201),
            "payload.reference: string_too_long",
        ),
        (
            "record_owner_payment",
            payment_payload(unit_id, received_date="2025-03"),
            "payload.received_date: date_format",
        ),
        (
            "bill_assessment",
            bill_payload(unit_id, due_date="03/01/2025"),
            "payload.due_date: date_format",
        ),
        (
            "bill_assessment",
            {**bill_payload(unit_id), "kind": "late_fee"},
            "payload.kind: extra_forbidden",
        ),
        (
            "record_vendor_invoice",
            invoice_payload(fresh, vendor_id, amount_cents=0),
            "payload.amount_cents: greater_than_equal",
        ),
        (
            "record_vendor_invoice",
            {**invoice_payload(fresh, vendor_id), "description": ""},
            "payload.description: string_too_short",
        ),
        (
            "record_vendor_invoice",
            {**invoice_payload(fresh, vendor_id), "description": "d" * 201},
            "payload.description: string_too_long",
        ),
        (
            "record_vendor_invoice",
            {**invoice_payload(fresh, vendor_id), "weight": 3},
            "payload.weight: extra_forbidden",
        ),
    ]
    client = world.client("admin")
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
        ), name
        set_company(world.company.id)
        assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}
    # A reference may be left out, be null, or be 200 characters.
    omitted = payment_payload(unit_id)
    del omitted["reference"]
    for payload, stored in (
        (omitted, None),
        (payment_payload(unit_id), None),
        (payment_payload(unit_id, reference="r" * 200), "r" * 200),
    ):
        result = executed("record_owner_payment", payload, world.admin)
        assert OwnerPayment.objects.get(pk=result["payment_id"]).reference == stored
    for method in ("ach", "check", "card"):
        result = executed(
            "record_owner_payment", payment_payload(unit_id, method=method), world.admin
        )
        assert OwnerPayment.objects.get(pk=result["payment_id"]).method == method


# --- Rule 7: who, through what, when ------------------------------------------


@pytest.mark.django_db
def test_document_entries_record_the_actor_the_command_and_the_request(
    world: World, fresh: Books, unit_id: UUID
) -> None:
    """Every entry a document command posts, its `prepaid_application`
    entries included, records the calling actor, the command's own name and
    the request id of the call's audit entry."""
    system = Actor.system(world.company.id)
    accountant = world.actors["accountant"]
    other_unit = world.fresh_unit(fresh.association_id)
    # Each call posts two entries: its own and one prepaid_application.
    pay(world.admin, other_unit, "2025-03-20", 100)
    calls = [
        (
            "bill_assessment",
            bill_payload(unit_id, "2025-04", "2025-04-01", 100),
            system,
        ),
        (
            "record_owner_payment",
            payment_payload(unit_id, "2025-03-10", 100),
            accountant,
        ),
        (
            "bill_assessment",
            bill_payload(other_unit, "2025-03", "2025-03-05", 100),
            accountant,
        ),
        (
            "record_vendor_invoice",
            invoice_payload(fresh, world.company.vendor_id),
            world.actors["manager"],
        ),
    ]
    posted = [1, 2, 2, 1]
    for (name, payload, actor), count in zip(calls, posted, strict=True):
        entries_before = set(
            JournalEntry.objects.filter(
                association_id=fresh.association_id
            ).values_list("id", flat=True)
        )
        outcome = run_command(name, payload, actor)
        assert outcome.outcome == "executed", (name, outcome)
        audit = audit_entry_of(outcome)
        new = JournalEntry.objects.filter(association_id=fresh.association_id).exclude(
            pk__in=entries_before
        )
        assert new.count() == count, name
        for entry in new:
            assert (entry.actor_type, entry.actor_id, entry.command_name) == (
                actor.type,
                actor.id,
                name,
            )
            assert entry.request_id == audit.request_id
            assert entry.posted_at is not None
        assert audit.association_id == fresh.association_id


# --- L3-17: roles and agents --------------------------------------------------


def _valid_document_payloads(world: World, books: Books) -> dict[str, dict[str, Any]]:
    """A payload each document command can execute right now, on a unit of
    its own."""
    return {
        "bill_assessment": bill_payload(world.fresh_unit(books.association_id)),
        "record_owner_payment": payment_payload(world.fresh_unit(books.association_id)),
        "record_vendor_invoice": invoice_payload(books, world.company.vendor_id),
    }


@pytest.mark.django_db
def test_document_role_matrix(world: World, fresh: Books) -> None:
    """`admin` and `accountant` get `executed` for all three; `manager` gets
    `executed` for `record_vendor_invoice` and `denied_permission` for the
    other two; `read_only` gets `denied_permission` for all three, and a
    denied call posts nothing."""
    expected_allowed = {
        "admin": {"bill_assessment", "record_owner_payment", "record_vendor_invoice"},
        "accountant": {
            "bill_assessment",
            "record_owner_payment",
            "record_vendor_invoice",
        },
        "manager": {"record_vendor_invoice"},
        "read_only": set(),
    }
    assert set(expected_allowed) == set(ROLES)
    wrong = []
    for role in ROLES:
        for name, payload in _valid_document_payloads(world, fresh).items():
            before = _state(fresh.association_id)
            entries = JournalEntry.objects.count()
            outcome = run_command(name, payload, world.actors[role])
            allowed = name in expected_allowed[role]
            expected: tuple[str, str | None] = (
                ("executed", None) if allowed else ("denied_permission", "forbidden")
            )
            if (outcome.outcome, outcome.error_code) != expected:
                wrong.append((name, role, outcome.outcome, outcome.error_code))
            assert JournalEntry.objects.count() == entries + (1 if allowed else 0)
            if not allowed:
                assert _state(fresh.association_id) == before
    assert wrong == []
    # Over HTTP a denied call is 403.
    for role, name in (
        ("manager", "bill_assessment"),
        ("manager", "record_owner_payment"),
        ("read_only", "record_vendor_invoice"),
    ):
        payload = _valid_document_payloads(world, fresh)[name]
        response = post_command(world.client(role), name, payload)
        assert (response.status_code, response.json()["error_code"]) == (
            403,
            "forbidden",
        )
        set_company(world.company.id)


@pytest.mark.django_db
def test_an_agents_document_call_is_proposed_and_posts_only_when_approved(
    world: World, fresh: Books
) -> None:
    """At the default level an agent's call of each document command ends
    `proposed` and nothing is posted; approving the proposal posts it."""
    for name, payload in _valid_document_payloads(world, fresh).items():
        before = table_counts()
        stored = _state(fresh.association_id)
        outcome = run_command(name, payload, world.agent)
        assert outcome.outcome == "proposed", (name, outcome)
        assert outcome.result is not None
        assert table_counts() == {
            **before,
            "proposal": before["proposal"] + 1,
            "command_result": before["command_result"] + 1,
            "audit_entry": before["audit_entry"] + 1,
        }
        assert _state(fresh.association_id)[:2] == stored[:2]
        proposal = Proposal.objects.get(pk=outcome.result["proposal_id"])
        assert (proposal.command_name, proposal.status) == (name, "pending")
        assert proposal.association_id == fresh.association_id

        entries = JournalEntry.objects.count()
        approval = run_command(
            "approve_proposal",
            {"proposal_id": str(proposal.id)},
            world.actors["accountant"],
        )
        assert approval.outcome == "executed", (name, approval)
        assert JournalEntry.objects.count() == entries + 1
    assert OwnerCharge.objects.filter(association_id=fresh.association_id).count() == 1
    assert OwnerPayment.objects.filter(association_id=fresh.association_id).count() == 1
    assert VendorBill.objects.filter(association_id=fresh.association_id).count() == 1
    # A manager may approve an invoice an agent proposed, and not a bill.
    for name, expected in (
        ("record_vendor_invoice", ("executed", None)),
        ("bill_assessment", ("denied_permission", "forbidden")),
    ):
        proposal_id = world.propose(name, _valid_document_payloads(world, fresh)[name])
        decided = run_command(
            "approve_proposal",
            {"proposal_id": str(proposal_id)},
            world.actors["manager"],
        )
        assert (decided.outcome, decided.error_code) == expected


# --- L3-18: replays -----------------------------------------------------------


@pytest.mark.django_db
def test_a_replayed_document_call_posts_nothing_more(
    world: World, fresh: Books, unit_id: UUID
) -> None:
    """The same key and payload returns the stored result for each of the
    three commands, in process and over HTTP, and no row is added."""
    # In an order that makes each call post applications as well.
    calls = {
        "record_owner_payment": payment_payload(unit_id, "2025-03-20", 250),
        "bill_assessment": bill_payload(unit_id, "2025-03", "2025-03-05", 100),
        "record_vendor_invoice": invoice_payload(fresh, world.company.vendor_id),
    }
    for name, payload in calls.items():
        key = f"replay-{name}"
        first = run_command(name, payload, world.admin, key)
        assert (first.outcome, first.replayed) == ("executed", False)
        after_first = table_counts()
        stored = _state(fresh.association_id)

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
        assert _state(fresh.association_id) == stored
        assert CommandResult.objects.filter(idempotency_key=key).count() == 1
        # The same key with another payload is refused, and posts nothing.
        changed = {**payload, "amount_cents": payload["amount_cents"] + 1}
        mismatch = run_command(name, changed, world.admin, key)
        assert mismatch.error_code == "key_reuse_mismatch"
        assert _state(fresh.association_id) == stored
    assert len(applications_of(unit_id)) == 1
    assert JournalLine.objects.filter(association_id=fresh.association_id).count() == 8

    # A refused call frees its key: the corrected call under it then posts.
    duplicate = bill_payload(unit_id, "2025-03", "2025-04-01", 100)
    refused = run_command("bill_assessment", duplicate, world.admin, "retry-key")
    assert refused.error_code == "duplicate"
    corrected = bill_payload(unit_id, "2025-04", "2025-04-01", 100)
    retried = run_command("bill_assessment", corrected, world.admin, "retry-key")
    assert (retried.outcome, retried.replayed) == ("executed", False)
    # The remaining 150 of the payment settles the new charge.
    assert retried.result is not None and retried.result["applied_cents"] == 100
