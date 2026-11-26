"""The two vendor payment commands, in process and over HTTP: approving a
bill and paying it (L6-1 to L6-7a, L6-9, L6-10).

Every test here ends with the check of L6-10: see `every_scenario_ties`.
"""

import datetime
from collections.abc import Iterator
from typing import Any, get_args
from uuid import UUID

import pytest

from actions.actor import Actor
from actions.execute import autonomy_level
from actions.models import CommandResult, Proposal, SpendCap
from actions.registry import registered_commands
from actions.tests.world import (
    ROLES,
    World,
    audit_entry_of,
    post_command,
    table_counts,
)
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, executed, run_command
from ledger.balances import fund_totals
from ledger.commands.pay_vendor_bill import (
    CheckNumber,
    PayVendorBillPayload,
    VendorPaymentMethod,
)
from ledger.models import (
    MAX_CHECK_NUMBER,
    MAX_PAYMENT_REFERENCE_LENGTH,
    VENDOR_PAYMENT_METHODS,
    Fund,
    JournalEntry,
    VendorBill,
    VendorBillApproval,
    VendorPayment,
)
from ledger.tests.books import (
    Books,
    books_of,
    close_period,
    journal,
    new_association,
    new_books,
    run_sql,
    set_up_payload,
)
from ledger.tests.documents import (
    assert_ties,
    day,
    document_lines,
    document_rows,
    new_vendor,
    no_problems,
    pay,
    problems,
)
from ledger.tests.payments import (
    FAR_FUTURE,
    approval_of,
    approve,
    approve_payload,
    balance,
    new_bill,
    pay_bill,
    pay_payload,
    payment_of,
    payment_rows,
)
from tenancy.context import set_company

MISSING = "01960000-0000-7000-8000-00000000dead"


@pytest.fixture(autouse=True)
def every_scenario_ties(world: World) -> Iterator[None]:
    """L6-10: after every scenario in this module, in every association of
    the company that has a ledger, the four check functions return no
    problem and every fund sums to zero, as of every date from the earliest
    entry to the latest, and as of a date after every approval."""
    yield
    set_company(world.company.id)
    with_a_ledger = set(Fund.objects.values_list("association_id", flat=True))
    assert world.association_id in with_a_ledger
    for association_id in with_a_ledger:
        assert_ties(association_id)
        assert problems(association_id, FAR_FUTURE) == no_problems()
        assert set(fund_totals(association_id, day(FAR_FUTURE)).values()) == {0}


@pytest.fixture
def fresh(world: World) -> Books:
    """A new association with a ledger for 2025, 10,000.00 of operating cash
    and 20,000.00 of reserve cash from January 1, and no other entry."""
    return new_books(world.admin, operating=1_000_000, reserve=2_000_000)


@pytest.fixture
def clients(world: World) -> dict[str, ApiClient]:
    """One signed-in client per staff role."""
    return {role: world.client(role) for role in ROLES}


def _approved_bill(
    world: World,
    books: Books,
    amount_cents: int = 12_500,
    invoice_date: str = "2025-03-10",
    approved_on: str = "2025-03-12",
    role: str = "expense_landscaping",
    approver: str = "manager",
) -> UUID:
    """A bill of the company's vendor, approved by the staff member with
    the role `approver`: by default the manager, who may not pay."""
    bill_id = new_bill(
        world.admin, books, world.company.vendor_id, amount_cents, invoice_date, role
    )
    approve(world.actors[approver], bill_id, approved_on)
    return bill_id


def _state(association_id: UUID) -> tuple[Any, ...]:
    """Everything a refused call must leave as it was: the journal, the
    documents, the approvals and the payments of an association, and the
    row counts of every table."""
    counts = table_counts()
    del counts["audit_entry"]
    return (
        journal(association_id),
        document_rows(association_id),
        payment_rows(association_id),
        counts,
    )


def _refused(
    world: World,
    clients: dict[str, ApiClient],
    name: str,
    payload: dict[str, Any],
    code: str,
    status: int = 409,
    role: str = "admin",
) -> None:
    """The call, made by the staff member with `role`, ends
    `rejected_invalid` with `code`, in process and over HTTP with `status`,
    and each time writes one audit entry."""
    audits = AuditEntry.objects.count()
    outcome = run_command(name, payload, world.actors[role])
    assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", code), outcome
    assert audit_entry_of(outcome).error_code == code
    response = post_command(clients[role], name, payload)
    assert response.status_code == status, response.content
    body = response.json()
    assert (body["outcome"], body["error_code"]) == ("rejected_invalid", code)
    set_company(world.company.id)
    assert AuditEntry.objects.count() == audits + 2


# --- L6-1: approving ----------------------------------------------------------


@pytest.mark.django_db
def test_approve_vendor_bill_records_who_and_when(
    world: World, fresh: Books, clients: dict[str, ApiClient]
) -> None:
    """`approve_vendor_bill` on an open bill ends `executed` and stores who
    approved it and the date given. It posts nothing. A second call ends
    `already_approved` and changes nothing."""
    association_id = fresh.association_id
    bill_id = new_bill(world.admin, fresh, world.company.vendor_id)
    counts, entries = table_counts(), journal(association_id)

    response = post_command(
        clients["manager"],
        "approve_vendor_bill",
        approve_payload(bill_id, "2025-03-12"),
    )

    assert response.status_code == 200, response.content
    body = response.json()
    set_company(world.company.id)
    assert body["outcome"] == "executed"
    assert set(body["result"]) == {"approval_id", "approved_on"}
    assert body["result"]["approved_on"] == "2025-03-12"
    approval = VendorBillApproval.objects.get(pk=body["result"]["approval_id"])
    assert (
        approval.company_id,
        approval.association_id,
        approval.bill_id,
        approval.approved_on,
        approval.approved_by_type,
        approval.approved_by_id,
    ) == (
        world.company.id,
        association_id,
        bill_id,
        datetime.date(2025, 3, 12),
        "staff",
        world.staff_ids["manager"],
    )
    assert AuditEntry.objects.get(pk=body["audit_id"]).association_id == association_id
    # An approval posts nothing: one row, the stored result and the audit
    # entry are all that was written.
    assert journal(association_id) == entries
    assert table_counts() == {
        **counts,
        "vendor_bill_approval": counts["vendor_bill_approval"] + 1,
        "command_result": counts["command_result"] + 1,
        "audit_entry": counts["audit_entry"] + 1,
    }

    # A second approval, by anyone and with any date or none.
    before = _state(association_id)
    for role, approved_on in (
        ("manager", "2025-03-12"),
        ("admin", "2025-03-20"),
        ("accountant", None),
    ):
        _refused(
            world,
            clients,
            "approve_vendor_bill",
            approve_payload(bill_id, approved_on),
            "already_approved",
            role=role,
        )
    assert _state(association_id) == before
    assert approval_of(bill_id).id == approval.id


@pytest.mark.django_db
def test_an_approval_with_no_date_is_dated_today_by_the_database(
    world: World, fresh: Books
) -> None:
    """With `approved_on` left out, and with it null, the approval is dated
    the database's current date, and the result says so."""
    ((today,),) = run_sql("SELECT CURRENT_DATE")
    assert isinstance(today, datetime.date) and today > datetime.date(2025, 12, 31)
    left_out = new_bill(world.admin, fresh, world.company.vendor_id)
    null = new_bill(world.admin, fresh, world.company.vendor_id)
    payloads: dict[UUID, dict[str, Any]] = {
        left_out: {"bill_id": str(left_out)},
        null: {"bill_id": str(null), "approved_on": None},
    }
    for bill_id, payload in payloads.items():
        outcome = run_command(
            "approve_vendor_bill", payload, world.actors["accountant"]
        )
        assert outcome.outcome == "executed", outcome
        assert outcome.result is not None
        assert outcome.result["approved_on"] == today.isoformat()
        approval = approval_of(bill_id)
        assert (approval.approved_on, approval.approved_by_id) == (
            today,
            world.staff_ids["accountant"],
        )

    # Today's date is held to the same rule as a date given: a bill dated
    # after today cannot be approved with no date. The books run for 2099.
    later = new_association(world.admin)
    executed("set_up_ledger", set_up_payload(later, "2099-01"), world.admin)
    later_books = books_of(later)
    not_yet = new_bill(
        world.admin, later_books, world.company.vendor_id, 500, "2099-06-01"
    )
    outcome = run_command(
        "approve_vendor_bill", approve_payload(not_yet), world.actors["accountant"]
    )
    assert (outcome.outcome, outcome.error_code) == (
        "rejected_invalid",
        "approved_before_invoice",
    )
    assert not VendorBillApproval.objects.filter(bill_id=not_yet).exists()


@pytest.mark.django_db
def test_approve_vendor_bill_refusals_and_what_it_does_not_need(
    world: World, fresh: Books, clients: dict[str, ApiClient]
) -> None:
    """An `approved_on` of the day before the invoice date ends
    `approved_before_invoice` and changes nothing; the invoice date itself
    is accepted. An unknown bill ends `not_found` and a date that is not a
    date `validation_error`. A bill is approved whatever the state of its
    month, and the system actor's approval records no id."""
    association_id = fresh.association_id
    vendor_id = world.company.vendor_id
    bill_id = new_bill(world.admin, fresh, vendor_id, 12_500, "2025-03-10")
    before = _state(association_id)

    _refused(
        world,
        clients,
        "approve_vendor_bill",
        approve_payload(bill_id, "2025-03-09"),
        "approved_before_invoice",
    )
    _refused(
        world,
        clients,
        "approve_vendor_bill",
        approve_payload(MISSING),
        "not_found",
        404,
    )
    for payload in (
        approve_payload(bill_id, "March 12"),
        approve_payload(bill_id, "2025-02-30"),
        approve_payload(bill_id, 20250312),
        {**approve_payload(bill_id, "2025-03-12"), "note": "extra"},
        {"approved_on": "2025-03-12"},
    ):
        _refused(
            world, clients, "approve_vendor_bill", payload, "validation_error", 422
        )
    assert _state(association_id) == before
    assert not VendorBillApproval.objects.filter(bill_id=bill_id).exists()

    # The invoice date itself.
    assert approve(world.admin, bill_id, "2025-03-10")["approved_on"] == "2025-03-10"

    # A bill of a closed month: an approval posts nothing.
    in_january = new_bill(world.admin, fresh, vendor_id, 700, "2025-01-20")
    close_period(fresh.periods["2025-01"].id)
    approve(world.actors["manager"], in_january, "2025-01-25")
    assert approval_of(in_january).approved_on == datetime.date(2025, 1, 25)

    # The system actor.
    by_system = new_bill(world.admin, fresh, vendor_id, 900, "2025-03-10")
    approve(Actor.system(world.company.id), by_system, "2025-03-11")
    approval = approval_of(by_system)
    assert (approval.approved_by_type, approval.approved_by_id) == ("system", None)


# --- L6-2: paying -------------------------------------------------------------


@pytest.mark.django_db
def test_pay_vendor_bill_entry(
    world: World, fresh: Books, clients: dict[str, ApiClient]
) -> None:
    """protects=paying a bill takes the amount out of the right fund's cash
    and off what the vendor is owed;
    fails_when=a line's account, side or amount differs, or the entry
    crosses funds;
    no_claim=one bill in each fund.
    """
    association_id = fresh.association_id
    vendor_id = world.company.vendor_id
    bill_id = _approved_bill(world, fresh, 12_500, "2025-03-10", "2025-03-12")
    number = VendorBill.objects.get(pk=bill_id).invoice_number
    counts = table_counts()
    assert balance(fresh, "operating_payable", "2025-03-31", vendor_id) == -12_500

    response = post_command(
        clients["accountant"],
        "pay_vendor_bill",
        pay_payload(bill_id, "2025-03-20", 12_500, check_number=1001),
    )

    assert response.status_code == 200, response.content
    result = response.json()["result"]
    set_company(world.company.id)
    assert set(result) == {"payment_id", "entry_id"}
    entry = JournalEntry.objects.get(pk=result["entry_id"])
    assert (entry.kind, entry.memo, entry.entry_date, entry.line_count) == (
        "vendor_payment",
        f"Payment of invoice {number}",
        datetime.date(2025, 3, 20),
        2,
    )
    # One entry of two lines, inside the operating fund: what the vendor is
    # owed goes down and so does operating cash.
    assert document_lines(entry.id) == [
        (1, "operating_payable", "operating", 12_500, None, vendor_id),
        (2, "operating_cash", "operating", -12_500, None, None),
    ]
    payment = VendorPayment.objects.get(pk=result["payment_id"])
    assert (
        payment.company_id,
        payment.association_id,
        payment.bill_id,
        payment.vendor_id,
        payment.paid_date,
        payment.amount_cents,
        payment.method,
        payment.check_number,
        payment.reference,
        payment.cash_account_id,
        payment.entry_id,
        payment.paid_by_type,
        payment.paid_by_id,
    ) == (
        world.company.id,
        association_id,
        bill_id,
        vendor_id,
        datetime.date(2025, 3, 20),
        12_500,
        "check",
        1001,
        None,
        fresh.accounts["operating_cash"].id,
        entry.id,
        "staff",
        world.staff_ids["accountant"],
    )
    assert table_counts() == {
        **counts,
        "journal_entry": counts["journal_entry"] + 1,
        "journal_line": counts["journal_line"] + 2,
        "vendor_payment": counts["vendor_payment"] + 1,
        "command_result": counts["command_result"] + 1,
        "audit_entry": counts["audit_entry"] + 1,
    }
    # The vendor is owed until the day before the payment, and not after.
    assert balance(fresh, "operating_payable", "2025-03-19", vendor_id) == -12_500
    assert balance(fresh, "operating_payable", "2025-03-20", vendor_id) == 0
    assert balance(fresh, "operating_cash", "2025-03-19") == 1_000_000
    assert balance(fresh, "operating_cash", "2025-03-20") == 1_000_000 - 12_500

    # A bill coded to a reserve expense is paid from the reserve fund's
    # cash, here by bank transfer.
    roofer = new_vendor(world.admin, "roofing")
    reserve_bill = new_bill(
        world.admin, fresh, roofer, 900_000, "2025-03-10", "expense_roofing"
    )
    approve(world.actors["manager"], reserve_bill, "2025-03-11")
    paid = pay_bill(
        world.admin,
        reserve_bill,
        "2025-03-15",
        900_000,
        method="ach",
        reference="  ACH-2025-0315 ",
    )
    assert document_lines(UUID(paid["entry_id"])) == [
        (1, "reserve_payable", "reserve", 900_000, None, roofer),
        (2, "reserve_cash", "reserve", -900_000, None, None),
    ]
    reserve_payment = payment_of(reserve_bill)
    assert (
        reserve_payment.method,
        reserve_payment.check_number,
        reserve_payment.reference,
        reserve_payment.cash_account_id,
        reserve_payment.paid_by_id,
    ) == (
        "ach",
        None,
        "ACH-2025-0315",
        fresh.accounts["reserve_cash"].id,
        world.staff_ids["admin"],
    )
    assert balance(fresh, "reserve_payable", "2025-03-31", roofer) == 0
    assert balance(fresh, "reserve_cash", "2025-03-31") == 2_000_000 - 900_000
    # Neither payment touched the other fund.
    assert balance(fresh, "operating_cash", "2025-03-31") == 1_000_000 - 12_500
    assert balance(fresh, "operating_payable", "2025-03-31") == 0
    assert set(fund_totals(association_id, day("2025-03-31")).values()) == {0}


@pytest.mark.django_db
def test_each_expense_account_is_paid_from_its_own_funds_cash(
    world: World, fresh: Books
) -> None:
    """A bill coded to the expense account of any of the twelve vendor
    trades is paid by a debit to its own fund's payable and a credit to its
    own fund's cash."""
    vendor_id = world.company.vendor_id
    assert len(OPERATING_TRADES) + len(RESERVE_TRADES) == 12
    for fund, trades in (("operating", OPERATING_TRADES), ("reserve", RESERVE_TRADES)):
        for trade in trades:
            role = f"expense_{trade}"
            assert fresh.accounts[role].type == "expense"
            bill_id = _approved_bill(
                world, fresh, 100, "2025-04-01", "2025-04-01", role
            )
            paid = pay_bill(world.admin, bill_id, "2025-04-02", 100)
            debit, credit = document_lines(UUID(paid["entry_id"]))
            assert debit == (1, f"{fund}_payable", fund, 100, None, vendor_id)
            assert credit == (2, f"{fund}_cash", fund, -100, None, None)
    assert balance(fresh, "operating_cash", "2025-04-30") == 1_000_000 - 900
    assert balance(fresh, "reserve_cash", "2025-04-30") == 2_000_000 - 300


# The twelve vendor trades by the fund that pays them, written out by hand
# from the chart in the parent spec.
OPERATING_TRADES = (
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
RESERVE_TRADES = ("roofing", "painting", "paving")


# --- L6-3: what pay_vendor_bill refuses ---------------------------------------


@pytest.mark.django_db
def test_pay_vendor_bill_refusals(
    world: World, fresh: Books, clients: dict[str, ApiClient]
) -> None:
    """Each refusal ends with its code, 409 over HTTP, and changes nothing:
    a bill that is not approved, one already paid, the approver paying, one
    cent more or less than the bill, the day before the approval, a closed
    month and a month the books do not have. An unknown bill ends
    `not_found`."""
    association_id = fresh.association_id
    vendor_id = world.company.vendor_id
    open_bill = new_bill(world.admin, fresh, vendor_id, 12_500, "2025-03-10")
    approved = _approved_bill(world, fresh, 12_500, "2025-03-10", "2025-03-12")
    by_accountant = _approved_bill(
        world, fresh, 12_500, "2025-03-10", "2025-03-12", approver="accountant"
    )
    paid = _approved_bill(world, fresh, 12_500, "2025-03-10", "2025-03-12")
    pay_bill(world.admin, paid, "2025-03-20", 12_500)
    # Approved in January, which is then closed, and for a day of a year the
    # books do not hold.
    january = _approved_bill(world, fresh, 12_500, "2025-01-05", "2025-01-06")
    close_period(fresh.periods["2025-01"].id)
    before = _state(association_id)

    def payment(
        bill_id: UUID, paid_date: str = "2025-03-20", cents: int = 12_500
    ) -> Any:
        return pay_payload(bill_id, paid_date, cents)

    refusals: list[tuple[dict[str, Any], str, str]] = [
        (payment(open_bill), "not_approved", "admin"),
        (payment(paid), "already_paid", "admin"),
        (payment(paid), "already_paid", "accountant"),
        (payment(by_accountant), "same_person", "accountant"),
        (payment(approved, cents=12_501), "amount_mismatch", "admin"),
        (payment(approved, cents=12_499), "amount_mismatch", "admin"),
        (payment(approved, "2025-03-11"), "paid_before_approval", "admin"),
        (payment(january, "2025-01-20"), "period_closed", "admin"),
        (payment(approved, "2026-01-05"), "no_period", "admin"),
        (payment(approved, "2024-12-31"), "paid_before_approval", "admin"),
    ]
    for payload, code, role in refusals:
        _refused(world, clients, "pay_vendor_bill", payload, code, role=role)
        assert _state(association_id) == before, code
    _refused(
        world, clients, "pay_vendor_bill", payment(UUID(MISSING)), "not_found", 404
    )
    assert _state(association_id) == before

    # The day of the approval itself is accepted, and so is the bill the
    # accountant approved once someone else pays it.
    pay_bill(world.admin, approved, "2025-03-12", 12_500)
    pay_bill(world.admin, by_accountant, "2025-03-20", 12_500)
    # The January bill is paid in February, which is open.
    pay_bill(world.actors["accountant"], january, "2025-02-01", 12_500)
    assert VendorPayment.objects.filter(association_id=association_id).count() == 4
    assert not VendorPayment.objects.filter(bill_id=open_bill).exists()


@pytest.mark.django_db
def test_a_check_number_and_a_reference_are_used_once_on_a_cash_account(
    world: World, fresh: Books, clients: dict[str, ApiClient]
) -> None:
    """A check number, and a reference, already used on that cash account
    ends `duplicate` and nothing is kept. The same check number on the other
    fund's cash account is accepted, and so is one used in another
    association."""
    association_id = fresh.association_id
    first, second, third = (
        _approved_bill(world, fresh, 500, "2025-03-10", "2025-03-10") for _ in range(3)
    )
    reserve = _approved_bill(
        world, fresh, 700, "2025-03-10", "2025-03-10", "expense_paving"
    )
    pay_bill(world.admin, first, "2025-03-15", 500, check_number=1001)
    pay_bill(world.admin, second, "2025-03-15", 500, method="ach", reference="ACH-77")
    before = _state(association_id)

    for payload in (
        pay_payload(third, "2025-03-16", 500, check_number=1001),
        pay_payload(third, "2025-04-02", 500, "ach", reference="ACH-77"),
        # Stripped before it is compared.
        pay_payload(third, "2025-03-16", 500, "ach", reference="  ACH-77  "),
    ):
        _refused(world, clients, "pay_vendor_bill", payload, "duplicate")
        # Nothing is kept: the entry the call posted went with it.
        assert _state(association_id) == before
    assert not VendorPayment.objects.filter(bill_id=third).exists()

    # The same check number and the same reference on the reserve account.
    pay_bill(world.admin, reserve, "2025-03-16", 700, check_number=1001)
    other_reserve = _approved_bill(
        world, fresh, 700, "2025-03-10", "2025-03-10", "expense_roofing"
    )
    pay_bill(
        world.admin, other_reserve, "2025-03-16", 700, method="ach", reference="ACH-77"
    )
    # A reference is not a check number: check 77 and reference "77" differ,
    # and the third bill is paid under another number.
    pay_bill(world.admin, third, "2025-03-16", 500, check_number=1002)
    # Another association of the company has cash accounts of its own.
    elsewhere = new_books(world.admin, operating=10_000)
    other_bill = _approved_bill(world, elsewhere, 500, "2025-03-10", "2025-03-10")
    pay_bill(world.admin, other_bill, "2025-03-15", 500, check_number=1001)
    here = VendorPayment.objects.filter(
        association_id__in=(association_id, elsewhere.association_id)
    )
    assert here.filter(check_number=1001).count() == 3
    assert here.filter(reference="ACH-77").count() == 2


# --- L6-3 and L6-3a: cash that can be spared ----------------------------------


@pytest.mark.django_db
def test_payment_never_exceeds_cash(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=a payment is refused when the account cannot spare the money
    on its date or on any later date;
    fails_when=a payment one cent above the balance is posted, one equal to
    it is refused, or a backdated payment takes money a later-dated payment
    already used;
    no_claim=the balance is the books', not a bank's.
    """
    # One cent short on the day the payment is dated.
    short = new_books(world.admin, operating=12_499, reserve=5_000_000)
    unit_id = world.fresh_unit(short.association_id)
    bill_id = _approved_bill(world, short, 12_500, "2025-03-10", "2025-03-10")
    before = _state(short.association_id)
    _refused(
        world,
        clients,
        "pay_vendor_bill",
        pay_payload(bill_id, "2025-03-20", 12_500),
        "insufficient_cash",
    )
    assert _state(short.association_id) == before
    # A cent that arrives the day after the payment's date does not help: on
    # that date the account still holds one cent less than the bill.
    pay(world.admin, unit_id, "2025-03-21", 1)
    assert balance(short, "operating_cash", "2025-03-20") == 12_499
    assert balance(short, "operating_cash", "2025-03-21") == 12_500
    before = _state(short.association_id)
    _refused(
        world,
        clients,
        "pay_vendor_bill",
        pay_payload(bill_id, "2025-03-20", 12_500),
        "insufficient_cash",
    )
    assert _state(short.association_id) == before
    # Dated the day the account holds exactly the amount, it is paid, and
    # the account is left with nothing.
    pay_bill(world.admin, bill_id, "2025-03-21", 12_500)
    assert balance(short, "operating_cash", "2025-03-21") == 0
    # The reserve fund's cash is not the operating fund's: an operating bill
    # of one cent is refused beside 50,000.00 of reserve cash, and a reserve
    # bill is paid beside an empty operating account.
    one_cent = _approved_bill(world, short, 1, "2025-03-22", "2025-03-22")
    _refused(
        world,
        clients,
        "pay_vendor_bill",
        pay_payload(one_cent, "2025-03-25", 1),
        "insufficient_cash",
    )
    paving = _approved_bill(
        world, short, 5_000_000, "2025-03-22", "2025-03-22", "expense_paving"
    )
    pay_bill(world.admin, paving, "2025-03-25", 5_000_000)
    assert balance(short, "reserve_cash", "2025-03-25") == 0
    roofing = _approved_bill(
        world, short, 1, "2025-03-22", "2025-03-22", "expense_roofing"
    )
    _refused(
        world,
        clients,
        "pay_vendor_bill",
        pay_payload(roofing, "2025-03-25", 1),
        "insufficient_cash",
    )

    # Backdating (L6-3a). The operating account holds 100 from January 1.
    books = new_books(world.admin, operating=100)
    association_id = books.association_id
    owner = world.fresh_unit(association_id)
    eighty, also_eighty, twenty, sixty_one, sixty = (
        _approved_bill(world, books, cents, "2025-01-02", "2025-01-02")
        for cents in (80, 80, 20, 61, 60)
    )

    def cash(as_of: str) -> int:
        return balance(books, "operating_cash", as_of)

    def refused(bill_id: UUID, paid_date: str, cents: int) -> None:
        before = _state(association_id)
        _refused(
            world,
            clients,
            "pay_vendor_bill",
            pay_payload(bill_id, paid_date, cents),
            "insufficient_cash",
        )
        assert _state(association_id) == before

    pay_bill(world.admin, eighty, "2025-01-20", 80)
    # The 10th holds 100, and 80 would leave it 20; but the 20th would go to
    # minus 60.
    assert (cash("2025-01-10"), cash("2025-01-20")) == (100, 20)
    refused(also_eighty, "2025-01-10", 80)
    pay_bill(world.admin, twenty, "2025-01-10", 20)
    assert (cash("2025-01-10"), cash("2025-01-20")) == (80, 0)
    # 60 comes in on the 15th.
    pay(world.admin, owner, "2025-01-15", 60)
    assert (cash("2025-01-10"), cash("2025-01-15"), cash("2025-01-20")) == (80, 140, 60)
    refused(sixty_one, "2025-01-10", 61)
    pay_bill(world.admin, sixty, "2025-01-10", 60)
    assert (cash("2025-01-10"), cash("2025-01-15"), cash("2025-01-20")) == (20, 80, 0)
    # Nothing is left to spare on the 20th or before it; the bill that was
    # refused twice can be paid once more cash is in.
    refused(also_eighty, "2025-01-31", 80)
    pay(world.admin, owner, "2025-02-01", 80)
    refused(also_eighty, "2025-01-31", 80)
    pay_bill(world.admin, also_eighty, "2025-02-01", 80)
    assert cash("2025-12-31") == 0


# --- L6-4: payload rules ------------------------------------------------------


@pytest.mark.django_db
def test_pay_vendor_bill_payload_rules(
    world: World, fresh: Books, clients: dict[str, ApiClient]
) -> None:
    """A check with a reference, a check with no number, a bank transfer
    with a check number, a bank transfer with no reference, a check number
    of 0 or of 1,000,000,000, an amount of 0 and a float amount each end
    `validation_error`, 422 over HTTP, and pay nothing. The bounds
    themselves are accepted."""
    association_id = fresh.association_id
    bill_id = _approved_bill(world, fresh, 12_500, "2025-03-10", "2025-03-10")
    base = {"bill_id": str(bill_id), "paid_date": "2025-03-20", "amount_cents": 12_500}
    check = {**base, "method": "check", "check_number": 1001}
    ach = {**base, "method": "ach", "reference": "ACH-1"}
    cases: list[tuple[dict[str, Any], str]] = [
        ({**check, "reference": "ACH-1"}, "payload: reference_not_allowed"),
        ({**base, "method": "check"}, "payload: check_number_required"),
        ({**check, "check_number": None}, "payload: check_number_required"),
        ({**ach, "check_number": 1001}, "payload: check_number_not_allowed"),
        ({**base, "method": "ach"}, "payload: reference_required"),
        ({**ach, "reference": None}, "payload: reference_required"),
        ({**check, "check_number": 0}, "payload.check_number: greater_than_equal"),
        (
            {**check, "check_number": 1_000_000_000},
            "payload.check_number: less_than_equal",
        ),
        ({**check, "check_number": -5}, "payload.check_number: greater_than_equal"),
        ({**check, "check_number": "1001"}, "payload.check_number: int_type"),
        ({**check, "check_number": 1001.0}, "payload.check_number: int_type"),
        ({**check, "check_number": True}, "payload.check_number: int_type"),
        ({**check, "amount_cents": 0}, "payload.amount_cents: greater_than_equal"),
        ({**check, "amount_cents": 12_500.0}, "payload.amount_cents: int_type"),
        ({**check, "amount_cents": 125.5}, "payload.amount_cents: int_type"),
        ({**check, "amount_cents": "12500"}, "payload.amount_cents: int_type"),
        ({**ach, "reference": ""}, "payload.reference: string_too_short"),
        ({**ach, "reference": "   "}, "payload.reference: string_too_short"),
        (
            {**ach, "reference": "r" * (MAX_PAYMENT_REFERENCE_LENGTH + 1)},
            "payload.reference: string_too_long",
        ),
        ({**check, "method": "card"}, "payload.method: literal_error"),
        ({**base, "check_number": 1001}, "payload.method: missing"),
        ({**check, "paid_date": "03/20/2025"}, "payload.paid_date: date_format"),
        ({**check, "memo": "extra"}, "payload.memo: extra_forbidden"),
    ]
    before = _state(association_id)
    for payload, detail in cases:
        outcome = run_command("pay_vendor_bill", payload, world.admin)
        assert (outcome.outcome, outcome.error_code, outcome.detail) == (
            "rejected_invalid",
            "validation_error",
            detail,
        ), payload
        response = post_command(clients["admin"], "pay_vendor_bill", payload)
        assert response.status_code == 422, (payload, response.content)
        body = response.json()
        assert (body["outcome"], body["error_code"], body["detail"]) == (
            "rejected_invalid",
            "validation_error",
            detail,
        ), payload
        set_company(world.company.id)
    assert _state(association_id) == before
    assert not VendorPayment.objects.filter(bill_id=bill_id).exists()

    # The largest check number, and the smallest, are accepted; so is a
    # reference of 100 characters, and the other method's field sent as null.
    pay_bill(world.admin, bill_id, "2025-03-20", 12_500, check_number=MAX_CHECK_NUMBER)
    smallest = _approved_bill(world, fresh, 100, "2025-03-10", "2025-03-10")
    executed(
        "pay_vendor_bill",
        {**pay_payload(smallest, "2025-03-20", 100, check_number=1), "reference": None},
        world.admin,
    )
    longest = _approved_bill(world, fresh, 100, "2025-03-10", "2025-03-10")
    reference = "r" * MAX_PAYMENT_REFERENCE_LENGTH
    executed(
        "pay_vendor_bill",
        {
            **pay_payload(longest, "2025-03-20", 100, "ach", reference=reference),
            "check_number": None,
        },
        world.admin,
    )
    assert payment_of(bill_id).check_number == 999_999_999
    assert payment_of(smallest).check_number == 1
    assert payment_of(longest).reference == reference


def test_payload_choices_match_the_table_constraints() -> None:
    """The methods and the check numbers a payload accepts are the ones the
    database accepts."""
    assert list(get_args(VendorPaymentMethod)) == VENDOR_PAYMENT_METHODS
    assert (MAX_CHECK_NUMBER, MAX_PAYMENT_REFERENCE_LENGTH) == (999_999_999, 100)
    bounds = [
        (getattr(item, "ge", None), getattr(item, "le", None))
        for item in get_args(CheckNumber)[1].metadata
    ]
    assert (1, None) in bounds and (None, MAX_CHECK_NUMBER) in bounds
    assert set(PayVendorBillPayload.model_fields) == {
        "bill_id",
        "paid_date",
        "amount_cents",
        "method",
        "check_number",
        "reference",
    }


# --- L6-5: roles ---------------------------------------------------------------


@pytest.mark.django_db
def test_vendor_payment_role_matrix(
    world: World, fresh: Books, clients: dict[str, ApiClient]
) -> None:
    """`approve_vendor_bill`: `admin`, `manager` and `accountant` get
    `executed`; `read_only` gets `denied_permission`. `pay_vendor_bill`:
    `admin` and `accountant` get `executed`; `manager` and `read_only` get
    `denied_permission`. A denied call writes nothing but its audit entry,
    and answers 403 over HTTP."""
    association_id = fresh.association_id
    vendor_id = world.company.vendor_id
    system = Actor.system(world.company.id)
    expected_allowed = {
        "admin": {"approve_vendor_bill", "pay_vendor_bill"},
        "accountant": {"approve_vendor_bill", "pay_vendor_bill"},
        "manager": {"approve_vendor_bill"},
        "read_only": set(),
    }
    assert set(expected_allowed) == set(ROLES)
    wrong = []
    for role in ROLES:
        to_approve = new_bill(world.admin, fresh, vendor_id, 100)
        # Approved by the system actor, so that no staff member is the
        # approver of the bill they are about to pay.
        to_pay = new_bill(world.admin, fresh, vendor_id, 100)
        approve(system, to_pay, "2025-03-10")
        calls = {
            "approve_vendor_bill": approve_payload(to_approve, "2025-03-11"),
            "pay_vendor_bill": pay_payload(to_pay, "2025-03-12", 100),
        }
        for name, payload in calls.items():
            allowed = name in expected_allowed[role]
            before = _state(association_id)
            outcome = run_command(name, payload, world.actors[role])
            expected: tuple[str, str | None] = (
                ("executed", None) if allowed else ("denied_permission", "forbidden")
            )
            if (outcome.outcome, outcome.error_code) != expected:
                wrong.append((name, role, outcome.outcome, outcome.error_code))
            if not allowed:
                assert _state(association_id) == before
                response = post_command(clients[role], name, payload)
                assert (response.status_code, response.json()["error_code"]) == (
                    403,
                    "forbidden",
                ), (name, role)
                set_company(world.company.id)
                assert _state(association_id) == before
    assert wrong == []
    assert (
        VendorBillApproval.objects.filter(
            association_id=association_id, approved_by_type="staff"
        ).count()
        == 3
    )
    assert VendorPayment.objects.filter(association_id=association_id).count() == 2


# --- L6-6: agents --------------------------------------------------------------


def _set_level(
    world: World, association_id: UUID | None, name: str, level: str
) -> None:
    payload: dict[str, Any] = {"command_name": name, "level": level}
    if association_id is not None:
        payload["association_id"] = str(association_id)
    executed("set_autonomy_level", payload, world.admin)


@pytest.mark.django_db
def test_agent_payment_is_held_to_level_and_cap(world: World, fresh: Books) -> None:
    """protects=an agent pays only at Auto and only up to its cap;
    fails_when=an agent's payment posts at the default level, above the
    cap, or with no cap set;
    no_claim=one agent, one association.
    """
    association_id = fresh.association_id
    agent, agent_id = world.agent, world.company.agent_id
    at_the_cap = _approved_bill(world, fresh, 10_000)
    # Approved by the admin, who therefore may not be the one to pay it.
    over_the_cap = _approved_bill(world, fresh, 10_001, approver="admin")

    def nothing_posted(before: tuple[Any, ...], outcome: Any, reason: str) -> Proposal:
        """The call became a proposal and nothing else: no entry, no
        payment."""
        assert outcome.result is not None
        after = _state(association_id)
        assert after[:3] == before[:3]
        assert after[3] == {
            **before[3],
            "proposal": before[3]["proposal"] + 1,
            "command_result": before[3]["command_result"] + 1,
        }
        proposal = Proposal.objects.get(pk=outcome.result["proposal_id"])
        assert (
            proposal.command_name,
            proposal.status,
            proposal.reason,
            proposal.association_id,
        ) == ("pay_vendor_bill", "pending", reason, association_id)
        return proposal

    # At the default level the call is proposed.
    assert autonomy_level(association_id, "pay_vendor_bill") == "suggest"
    before = _state(association_id)
    first = pay_payload(at_the_cap, "2025-03-20", 10_000)
    outcome = run_command("pay_vendor_bill", first, agent)
    assert outcome.outcome == "proposed", outcome
    left_pending = nothing_posted(before, outcome, "suggest")

    # At Auto with no cap, any payment is held: no cap is a cap of zero.
    _set_level(world, association_id, "pay_vendor_bill", "auto")
    assert not SpendCap.objects.filter(command_name="pay_vendor_bill").exists()
    before = _state(association_id)
    outcome = run_command("pay_vendor_bill", first, agent)
    assert outcome.outcome == "held_over_cap", outcome
    nothing_posted(before, outcome, "over_cap")

    # At Auto with a cap of 10,000 cents: 10,000 is paid, by the agent.
    executed(
        "set_spend_cap",
        {
            "association_id": str(association_id),
            "command_name": "pay_vendor_bill",
            "cap_cents": 10_000,
        },
        world.admin,
    )
    outcome = run_command("pay_vendor_bill", first, agent)
    assert outcome.outcome == "executed", outcome
    payment = payment_of(at_the_cap)
    assert (payment.amount_cents, payment.paid_by_type, payment.paid_by_id) == (
        10_000,
        "agent",
        agent_id,
    )
    entry = JournalEntry.objects.get(pk=payment.entry_id)
    assert (entry.actor_type, entry.actor_id) == ("agent", agent_id)

    # 10,001 is held, and nothing is posted.
    before = _state(association_id)
    held_payload = pay_payload(over_the_cap, "2025-03-20", 10_001)
    outcome = run_command("pay_vendor_bill", held_payload, agent)
    assert outcome.outcome == "held_over_cap", outcome
    held = nothing_posted(before, outcome, "over_cap")
    assert not VendorPayment.objects.filter(bill_id=over_the_cap).exists()

    # A staff member who approves the held payment is its payer. So the
    # bill's approver cannot: the approval of the proposal ends as that
    # person's own payment would, and nothing is posted.
    before = _state(association_id)
    by_the_approver = run_command(
        "approve_proposal", {"proposal_id": str(held.id)}, world.admin
    )
    assert (by_the_approver.outcome, by_the_approver.error_code) == (
        "rejected_invalid",
        "same_person",
    )
    assert _state(association_id) == before
    assert Proposal.objects.get(pk=held.id).status == "pending"
    assert not VendorPayment.objects.filter(bill_id=over_the_cap).exists()
    approval = run_command(
        "approve_proposal", {"proposal_id": str(held.id)}, world.actors["accountant"]
    )
    assert approval.outcome == "executed", approval
    payment = payment_of(over_the_cap)
    assert (payment.amount_cents, payment.paid_by_type, payment.paid_by_id) == (
        10_001,
        "staff",
        world.staff_ids["accountant"],
    )
    entry = JournalEntry.objects.get(pk=payment.entry_id)
    assert (entry.actor_type, entry.actor_id, entry.command_name) == (
        "staff",
        world.staff_ids["accountant"],
        "pay_vendor_bill",
    )

    # The proposal left pending is for a bill that has since been paid: its
    # approval ends as the payment would, and pays nothing twice.
    before = _state(association_id)
    stale = run_command(
        "approve_proposal",
        {"proposal_id": str(left_pending.id)},
        world.actors["accountant"],
    )
    assert (stale.outcome, stale.error_code) == ("rejected_invalid", "already_paid")
    assert _state(association_id) == before
    assert Proposal.objects.get(pk=left_pending.id).status == "pending"

    # The cap is per association: in another one, at Auto for the whole
    # company, there is none, and one cent is held.
    elsewhere = new_books(world.admin, operating=50_000)
    _set_level(world, None, "pay_vendor_bill", "auto")
    one_cent = _approved_bill(world, elsewhere, 1)
    before_elsewhere = _state(elsewhere.association_id)
    outcome = run_command(
        "pay_vendor_bill", pay_payload(one_cent, "2025-03-20", 1), agent
    )
    assert outcome.outcome == "held_over_cap", outcome
    assert _state(elsewhere.association_id)[:3] == before_elsewhere[:3]
    assert VendorPayment.objects.filter(paid_by_type="agent").count() == 1


@pytest.mark.django_db
def test_approver_cannot_pay(
    world: World, fresh: Books, clients: dict[str, ApiClient]
) -> None:
    """protects=no one person can both approve and pay a bill;
    fails_when=the approver's payment is posted, as staff, through an
    agent's proposal, or as the system actor twice;
    no_claim=two staff members of one company.
    """
    association_id = fresh.association_id
    accountant, admin = world.actors["accountant"], world.admin

    # As staff: the accountant approves, and then cannot pay.
    by_accountant = _approved_bill(world, fresh, 12_500, approver="accountant")
    before = _state(association_id)
    _refused(
        world,
        clients,
        "pay_vendor_bill",
        pay_payload(by_accountant, "2025-03-20", 12_500),
        "same_person",
        role="accountant",
    )
    assert _state(association_id) == before
    # Another staff member can, and is recorded as the payer.
    pay_bill(admin, by_accountant, "2025-03-20", 12_500)
    assert (
        approval_of(by_accountant).approved_by_id,
        payment_of(by_accountant).paid_by_id,
    ) == (world.staff_ids["accountant"], world.staff_ids["admin"])

    # Through an agent's proposal: the admin approves the bill, the agent
    # proposes the payment, and the admin's approval of the proposal would
    # make the admin the payer.
    by_admin = _approved_bill(world, fresh, 12_500, approver="admin")
    proposal_id = world.propose(
        "pay_vendor_bill", pay_payload(by_admin, "2025-03-20", 12_500)
    )
    before = _state(association_id)
    for _ in range(2):
        decided = run_command(
            "approve_proposal", {"proposal_id": str(proposal_id)}, admin
        )
        assert (decided.outcome, decided.error_code) == (
            "rejected_invalid",
            "same_person",
        )
    response = post_command(
        clients["admin"], "approve_proposal", {"proposal_id": str(proposal_id)}
    )
    assert (response.status_code, response.json()["error_code"]) == (409, "same_person")
    set_company(world.company.id)
    assert _state(association_id) == before
    assert Proposal.objects.get(pk=proposal_id).status == "pending"
    assert not VendorPayment.objects.filter(bill_id=by_admin).exists()
    # The accountant's approval of the same proposal pays it.
    executed("approve_proposal", {"proposal_id": str(proposal_id)}, accountant)
    payment = payment_of(by_admin)
    assert (payment.paid_by_type, payment.paid_by_id) == (
        "staff",
        world.staff_ids["accountant"],
    )

    # As the system actor twice: both have no id, and count as the same.
    system = Actor.system(world.company.id)
    by_system = new_bill(admin, fresh, world.company.vendor_id, 700)
    approve(system, by_system, "2025-03-12")
    before = _state(association_id)
    outcome = run_command(
        "pay_vendor_bill", pay_payload(by_system, "2025-03-20", 700), system
    )
    assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", "same_person")
    assert _state(association_id) == before
    pay_bill(admin, by_system, "2025-03-20", 700)
    # And the other way about: a staff member approves, the system pays.
    by_staff = _approved_bill(world, fresh, 300)
    pay_bill(system, by_staff, "2025-03-20", 300)
    assert (
        payment_of(by_staff).paid_by_type,
        payment_of(by_staff).paid_by_id,
    ) == ("system", None)

    # As an agent twice: the agent approves at Auto, and then cannot pay
    # even at Auto and within its cap.
    _set_level(world, association_id, "approve_vendor_bill", "auto")
    _set_level(world, association_id, "pay_vendor_bill", "auto")
    executed(
        "set_spend_cap",
        {
            "association_id": str(association_id),
            "command_name": "pay_vendor_bill",
            "cap_cents": 1_000,
        },
        admin,
    )
    by_agent = new_bill(admin, fresh, world.company.vendor_id, 900)
    approve(world.agent, by_agent, "2025-03-12")
    assert approval_of(by_agent).approved_by_id == world.company.agent_id
    before = _state(association_id)
    outcome = run_command(
        "pay_vendor_bill", pay_payload(by_agent, "2025-03-20", 900), world.agent
    )
    assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", "same_person")
    assert _state(association_id) == before
    # The same agent pays a bill a staff member approved.
    by_manager = _approved_bill(world, fresh, 900)
    pay_bill(world.agent, by_manager, "2025-03-20", 900)
    assert payment_of(by_manager).paid_by_type == "agent"


# --- L6-7: the spend cap -------------------------------------------------------


@pytest.mark.django_db
def test_set_spend_cap_accepts_pay_vendor_bill(world: World, fresh: Books) -> None:
    """`set_spend_cap` accepts `pay_vendor_bill`, for an association and for
    the whole company, and still refuses a command that moves no money,
    `approve_vendor_bill` among them."""
    for scope in ({"association_id": str(fresh.association_id)}, {}):
        result = executed(
            "set_spend_cap",
            {**scope, "command_name": "pay_vendor_bill", "cap_cents": 250_000},
            world.admin,
        )
        assert result == {"cap_cents": 250_000}
    assert sorted(
        SpendCap.objects.filter(command_name="pay_vendor_bill").values_list(
            "association_id", "cap_cents"
        ),
        key=str,
    ) == sorted([(fresh.association_id, 250_000), (None, 250_000)], key=str)
    caps = SpendCap.objects.count()
    for name in ("approve_vendor_bill", "record_vendor_invoice", "post_journal_entry"):
        outcome = run_command(
            "set_spend_cap", {"command_name": name, "cap_cents": 100}, world.admin
        )
        assert (outcome.outcome, outcome.error_code, outcome.detail) == (
            "rejected_invalid",
            "validation_error",
            "payload.command_name: command_moves_no_money",
        ), name
    assert SpendCap.objects.count() == caps
    # Which commands move money is listed in full in the action layer's own
    # test of the cap; this one is among them.
    commands = registered_commands()
    assert commands["pay_vendor_bill"].moves_money is True
    assert commands["approve_vendor_bill"].moves_money is False


# --- L6-9: replays -------------------------------------------------------------


@pytest.mark.django_db
def test_a_replayed_payment_call_posts_nothing_more(
    world: World, fresh: Books, clients: dict[str, ApiClient]
) -> None:
    """The same key and payload returns the stored result for both
    commands, in process and over HTTP, and no row is added. The same key
    with another payload, or from another person, is refused. A refused
    call frees its key."""
    association_id = fresh.association_id
    manager, accountant = world.actors["manager"], world.actors["accountant"]
    bill_id = new_bill(world.admin, fresh, world.company.vendor_id)
    # The first approval is dated by the database, so the stored result
    # holds the date a replay must return.
    dated_today = new_bill(world.admin, fresh, world.company.vendor_id)
    calls: list[tuple[str, Actor, str, dict[str, Any], dict[str, Any]]] = [
        (
            "approve_vendor_bill",
            manager,
            "manager",
            approve_payload(dated_today),
            approve_payload(dated_today, "2025-03-12"),
        ),
        (
            "approve_vendor_bill",
            manager,
            "manager",
            approve_payload(bill_id, "2025-03-12"),
            approve_payload(bill_id, "2025-03-13"),
        ),
        (
            "pay_vendor_bill",
            accountant,
            "accountant",
            pay_payload(bill_id, "2025-03-20", 12_500, check_number=4242),
            pay_payload(bill_id, "2025-03-20", 12_500, check_number=4243),
        ),
    ]
    for number, (name, actor, role, payload, changed) in enumerate(calls):
        key = f"replay-{number}"
        first = run_command(name, payload, actor, key)
        assert (first.outcome, first.replayed) == ("executed", False), first
        after_first = table_counts()
        stored = _state(association_id)

        again = run_command(name, payload, actor, key)
        assert again.replayed is True
        assert (again.outcome, again.result, again.audit_id) == (
            first.outcome,
            first.result,
            first.audit_id,
        )
        over_http = post_command(clients[role], name, payload, key)
        assert over_http.status_code == 200
        assert over_http.json()["result"] == first.result
        set_company(world.company.id)
        assert table_counts() == after_first
        assert _state(association_id) == stored
        assert CommandResult.objects.filter(idempotency_key=key).count() == 1
        # The same key with another payload, and from another person.
        for other_payload, other_actor in ((changed, actor), (payload, world.admin)):
            mismatch = run_command(name, other_payload, other_actor, key)
            assert mismatch.error_code == "key_reuse_mismatch"
        assert _state(association_id) == stored
        # The same call under a new key is a second call, and is refused as
        # one.
        retried = run_command(name, payload, actor)
        assert (retried.outcome, retried.error_code) == (
            "rejected_invalid",
            "already_approved" if name == "approve_vendor_bill" else "already_paid",
        )
        assert _state(association_id) == stored
    assert VendorBillApproval.objects.filter(association_id=association_id).count() == 2
    assert VendorPayment.objects.filter(association_id=association_id).count() == 1

    # A refused call frees its key: the corrected call under it then pays.
    second = _approved_bill(world, fresh, 700)
    refused = run_command(
        "pay_vendor_bill", pay_payload(second, "2025-03-20", 701), accountant, "retry"
    )
    assert refused.error_code == "amount_mismatch"
    assert not CommandResult.objects.filter(idempotency_key="retry").exists()
    retried = run_command(
        "pay_vendor_bill", pay_payload(second, "2025-03-20", 700), accountant, "retry"
    )
    assert (retried.outcome, retried.replayed) == ("executed", False)
    assert payment_of(second).amount_cents == 700


# --- L6-10: ties ---------------------------------------------------------------


@pytest.mark.django_db
def test_a_bill_paid_in_a_later_month_is_owed_at_the_end_of_the_first(
    world: World, fresh: Books
) -> None:
    """A bill invoiced in January and paid in February shows the vendor
    owed at the end of January and not owed at the end of February, and the
    four checks return no problem at both month ends and on every day
    between."""
    association_id = fresh.association_id
    vendor_id = world.company.vendor_id
    bill_id = _approved_bill(world, fresh, 61_250, "2025-01-20", "2025-02-01")
    pay_bill(world.admin, bill_id, "2025-02-05", 61_250)

    assert balance(fresh, "operating_payable", "2025-01-31", vendor_id) == -61_250
    assert balance(fresh, "operating_payable", "2025-02-04", vendor_id) == -61_250
    assert balance(fresh, "operating_payable", "2025-02-05", vendor_id) == 0
    assert balance(fresh, "operating_payable", "2025-02-28", vendor_id) == 0
    for month_end in ("2025-01-31", "2025-02-28", "2025-12-31"):
        assert problems(association_id, month_end) == no_problems()
        assert set(fund_totals(association_id, day(month_end)).values()) == {0}
    assert_ties(association_id)
    # The approval and the payment enter the checks on their own dates.
    assert approval_of(bill_id).approved_on == datetime.date(2025, 2, 1)
    assert payment_of(bill_id).paid_date == datetime.date(2025, 2, 5)


@pytest.mark.django_db
def test_the_fixtures_bill_is_approved_and_paid(two_companies: TwoCompanies) -> None:
    """After the fixture's commands, in both companies, the first
    association's bill is approved by the system actor on 2025-02-01 and
    paid by the admin on 2025-02-05 with check 1001; the books tie on every
    date; the vendor is owed 12,500 cents at the end of January and nothing
    at the end of February; and no January balance changed."""
    for company in (two_companies.a, two_companies.b):
        set_company(company.id)
        association_id = company.association_ids[0]
        books = books_of(association_id)
        approval = approval_of(company.bill_id)
        assert (
            approval.approved_on,
            approval.approved_by_type,
            approval.approved_by_id,
        ) == (datetime.date(2025, 2, 1), "system", None)
        payment = payment_of(company.bill_id)
        assert (
            payment.paid_date,
            payment.amount_cents,
            payment.method,
            payment.check_number,
            payment.reference,
            payment.cash_account_id,
            payment.paid_by_type,
            payment.paid_by_id,
            payment.vendor_id,
        ) == (
            datetime.date(2025, 2, 5),
            12_500,
            "check",
            1001,
            None,
            books.accounts["operating_cash"].id,
            "staff",
            company.admin_id,
            company.vendor_id,
        )
        assert_ties(association_id)
        for period in books.periods.values():
            assert problems(association_id, period.last_day) == no_problems()
        vendor_id = company.vendor_id
        assert balance(books, "operating_payable", "2025-01-31", vendor_id) == -12_500
        assert balance(books, "operating_payable", "2025-02-28", vendor_id) == 0
        assert balance(books, "operating_cash", "2025-01-31") == 145_000
        assert balance(books, "operating_cash", "2025-02-04") == 145_000
        assert balance(books, "operating_cash", "2025-02-05") == 132_500
        assert VendorBillApproval.objects.count() == 1
        assert VendorPayment.objects.count() == 1
