"""Test support for the owner and vendor documents: payload builders, the
three commands as a test calls them, what a unit owes on a date, the four
checks run together, and documents written by raw SQL around the commands.

Not a test module.
"""

import datetime
import itertools
from typing import Any
from uuid import UUID, uuid4

from django.db.models import Sum

from actions.actor import Actor
from conftest import executed
from ledger.balances import fund_totals
from ledger.checks import (
    bank_problems,
    document_link_problems,
    interfund_problems,
    owner_ledger_problems,
    vendor_ledger_problems,
)
from ledger.models import (
    JournalEntry,
    JournalLine,
    OwnerApplication,
    OwnerCharge,
    OwnerPayment,
)
from ledger.tests.books import Books, insert_entry, insert_line, run_sql

DOCUMENT_TABLES = ("owner_charge", "owner_payment", "owner_application", "vendor_bill")
# Every check of ledger/checks.py: the four that tie the documents to the
# journal and, since M1 child 7, the bank check beside them.
CHECKS = {
    "owner_ledger_problems": owner_ledger_problems,
    "vendor_ledger_problems": vendor_ledger_problems,
    "interfund_problems": interfund_problems,
    "document_link_problems": document_link_problems,
    "bank_problems": bank_problems,
}


def day(text: str) -> datetime.date:
    return datetime.date.fromisoformat(text)


# --- Payloads and calls ------------------------------------------------------


def bill_payload(
    unit_id: UUID,
    period_label: str = "2025-03",
    due_date: str = "2025-03-01",
    amount_cents: Any = 10_000,
    reserve_cents: Any = 0,
) -> dict[str, Any]:
    return {
        "unit_id": str(unit_id),
        "period_label": period_label,
        "due_date": due_date,
        "amount_cents": amount_cents,
        "reserve_cents": reserve_cents,
    }


def payment_payload(
    unit_id: UUID,
    received_date: str = "2025-03-05",
    amount_cents: Any = 10_000,
    method: str = "ach",
    reference: str | None = None,
) -> dict[str, Any]:
    return {
        "unit_id": str(unit_id),
        "received_date": received_date,
        "amount_cents": amount_cents,
        "method": method,
        "reference": reference,
    }


def invoice_payload(
    books: Books,
    vendor_id: UUID,
    role: str = "expense_landscaping",
    invoice_date: str = "2025-03-15",
    amount_cents: Any = 7_500,
    invoice_number: str | None = None,
    **overrides: Any,
) -> dict[str, Any]:
    """A record_vendor_invoice payload for the books' association, coded to
    the account with `role`, under an invoice number no other call used."""
    return {
        "association_id": str(books.association_id),
        "vendor_id": str(vendor_id),
        "invoice_number": invoice_number or f"INV-{uuid4().hex[:10]}",
        "invoice_date": invoice_date,
        "amount_cents": amount_cents,
        "expense_account_id": books.account_id(role),
        "description": "Monthly service",
        **{name: str(value) for name, value in overrides.items()},
    }


def bill(
    actor: Actor,
    unit_id: UUID,
    period_label: str,
    due_date: str,
    amount_cents: int,
    reserve_cents: int = 0,
) -> dict[str, Any]:
    """Run bill_assessment, which must succeed, and return its result."""
    return executed(
        "bill_assessment",
        bill_payload(unit_id, period_label, due_date, amount_cents, reserve_cents),
        actor,
    )


def pay(
    actor: Actor, unit_id: UUID, received_date: str, amount_cents: int
) -> dict[str, Any]:
    """Run record_owner_payment, which must succeed, and return its result."""
    return executed(
        "record_owner_payment",
        payment_payload(unit_id, received_date, amount_cents),
        actor,
    )


def invoice(
    actor: Actor,
    books: Books,
    vendor_id: UUID,
    role: str,
    invoice_date: str,
    amount_cents: int,
) -> dict[str, Any]:
    """Run record_vendor_invoice, which must succeed, and return its result."""
    return executed(
        "record_vendor_invoice",
        invoice_payload(books, vendor_id, role, invoice_date, amount_cents),
        actor,
    )


def new_vendor(actor: Actor, trade: str = "plumbing") -> UUID:
    result = executed(
        "create_vendor", {"name": f"Vendor {uuid4().hex[:10]}", "trade": trade}, actor
    )
    return UUID(result["vendor_id"])


# --- What is stored ----------------------------------------------------------

# One stored line: (line number, account role, fund code, signed cents, unit
# id, vendor id).
StoredLine = tuple[int, str, str, int, UUID | None, UUID | None]


def document_lines(entry_id: UUID) -> list[StoredLine]:
    """The lines of an entry in line order, with the unit and vendor of each."""
    return list(
        JournalLine.objects.filter(entry_id=entry_id)
        .order_by("line_number")
        .values_list(
            "line_number",
            "account__role",
            "fund__code",
            "amount_cents",
            "unit_id",
            "vendor_id",
        )
    )


def entries_of(association_id: UUID, kind: str) -> list[JournalEntry]:
    """The association's entries of one kind, oldest id first."""
    return list(
        JournalEntry.objects.filter(association_id=association_id, kind=kind).order_by(
            "id"
        )
    )


def unit_balances(books: Books, unit_id: UUID, as_of: str) -> tuple[int, int]:
    """(receivable, prepaid) of a unit as of a date, from its journal lines:
    what it owes as a debit balance and what it has in credit as a credit
    balance, so both are zero or more when the books are sound."""
    sums = {"assessments_receivable": 0, "prepaid_assessments": 0}
    for role, cents in JournalLine.objects.filter(
        association_id=books.association_id,
        unit_id=unit_id,
        entry__entry_date__lte=as_of,
    ).values_list("account__role", "amount_cents"):
        sums[role] += cents
    return sums["assessments_receivable"], -sums["prepaid_assessments"]


def _applied(**scope: UUID) -> int:
    total = OwnerApplication.objects.filter(**scope).aggregate(
        total=Sum("amount_cents")
    )["total"]
    return int(total or 0)


def open_cents(charge_id: UUID) -> int:
    """What a charge still has open: its amount less its applications."""
    charge = OwnerCharge.objects.get(pk=charge_id)
    return charge.amount_cents - _applied(charge_id=charge_id)


def unapplied_cents(payment_id: UUID) -> int:
    """What a payment still has unapplied: its amount less its applications."""
    payment = OwnerPayment.objects.get(pk=payment_id)
    return payment.amount_cents - _applied(payment_id=payment_id)


# One application: (charge id, payment id, cents, effective date, entry id).
StoredApplication = tuple[UUID, UUID, int, datetime.date, UUID]


def applications_of(unit_id: UUID) -> list[StoredApplication]:
    """A unit's applications, in the order they were made."""
    return list(
        OwnerApplication.objects.filter(unit_id=unit_id)
        .order_by("id")
        .values_list(
            "charge_id", "payment_id", "amount_cents", "effective_date", "entry_id"
        )
    )


def document_rows(association_id: UUID) -> dict[str, list[tuple[Any, ...]]]:
    """Every document row of an association, as stored."""
    return {
        table: run_sql(
            f"SELECT * FROM {table} WHERE association_id = %s ORDER BY id",
            [association_id],
        )
        for table in DOCUMENT_TABLES
    }


# --- The four checks ---------------------------------------------------------


def problems(association_id: UUID, as_of: str | datetime.date) -> dict[str, list[str]]:
    """What each of the four checks reports for an association as of a date."""
    date = day(as_of) if isinstance(as_of, str) else as_of
    return {name: check(association_id, date) for name, check in CHECKS.items()}


def no_problems() -> dict[str, list[str]]:
    return {name: [] for name in CHECKS}


def assert_ties(association_id: UUID) -> None:
    """L3-12: the four checks return no problem, and every fund sums to
    zero, as of every date from the association's earliest entry to its
    latest."""
    dates = sorted(
        JournalEntry.objects.filter(association_id=association_id).values_list(
            "entry_date", flat=True
        )
    )
    if not dates:
        return
    date = dates[0]
    while date <= dates[-1]:
        assert problems(association_id, date) == no_problems(), date
        assert set(fund_totals(association_id, date).values()) == {0}, date
        date += datetime.timedelta(days=1)


# --- Documents written by raw SQL, around the commands -----------------------


_label_numbers = itertools.count()


def _next_period_label() -> str:
    """A period label no earlier call returned, so that charges written by
    raw SQL for one unit never collide on the unique key."""
    number = next(_label_numbers)
    return f"{3000 + number // 12:04d}-{number % 12 + 1:02d}"


def _insert(table: str, row: dict[str, Any], using: str = "default") -> UUID:
    names = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    ((row_id,),) = run_sql(
        f"INSERT INTO {table} ({names}) VALUES ({marks}) RETURNING id",
        list(row.values()),
        using,
    )
    assert isinstance(row_id, UUID)
    return row_id


def insert_charge(
    books: Books,
    unit_id: UUID,
    entry_id: UUID,
    due_date: str,
    amount_cents: int,
    reserve_cents: int = 0,
    using: str = "default",
    **columns: Any,
) -> UUID:
    """Insert an owner_charge row by raw SQL. `columns` overrides any column."""
    return _insert(
        "owner_charge",
        {
            "company_id": books.company_id,
            "association_id": books.association_id,
            "unit_id": unit_id,
            "kind": "assessment",
            "period_label": _next_period_label(),
            "due_date": due_date,
            "amount_cents": amount_cents,
            "reserve_cents": reserve_cents,
            "entry_id": entry_id,
            **columns,
        },
        using,
    )


def insert_payment(
    books: Books,
    unit_id: UUID,
    entry_id: UUID,
    received_date: str,
    amount_cents: int,
    using: str = "default",
    **columns: Any,
) -> UUID:
    """Insert an owner_payment row by raw SQL. `columns` overrides any column."""
    return _insert(
        "owner_payment",
        {
            "company_id": books.company_id,
            "association_id": books.association_id,
            "unit_id": unit_id,
            "received_date": received_date,
            "amount_cents": amount_cents,
            "method": "ach",
            "entry_id": entry_id,
            **columns,
        },
        using,
    )


def insert_application(
    books: Books,
    unit_id: UUID,
    charge_id: UUID,
    payment_id: UUID,
    entry_id: UUID,
    effective_date: str,
    amount_cents: int,
    using: str = "default",
    **columns: Any,
) -> UUID:
    """Insert an owner_application row by raw SQL. `columns` overrides any
    column."""
    return _insert(
        "owner_application",
        {
            "company_id": books.company_id,
            "association_id": books.association_id,
            "unit_id": unit_id,
            "charge_id": charge_id,
            "payment_id": payment_id,
            "amount_cents": amount_cents,
            "effective_date": effective_date,
            "entry_id": entry_id,
            **columns,
        },
        using,
    )


def insert_bill(
    books: Books,
    vendor_id: UUID,
    entry_id: UUID,
    invoice_date: str,
    amount_cents: int,
    role: str = "expense_landscaping",
    using: str = "default",
    **columns: Any,
) -> UUID:
    """Insert a vendor_bill row by raw SQL, coded to the account with `role`.
    `columns` overrides any column."""
    return _insert(
        "vendor_bill",
        {
            "company_id": books.company_id,
            "association_id": books.association_id,
            "vendor_id": vendor_id,
            "invoice_number": f"RAW-{uuid4().hex[:10]}",
            "invoice_date": invoice_date,
            "amount_cents": amount_cents,
            "expense_account_id": books.accounts[role].id,
            "description": "Written by raw SQL",
            "entry_id": entry_id,
            **columns,
        },
        using,
    )


def raw_charge(
    books: Books, unit_id: UUID, due_date: str, amount_cents: int, **columns: Any
) -> tuple[UUID, UUID]:
    """A sound charge with no reserve share, written by raw SQL: the entry
    bill_assessment would post and the charge row that points at it. Nothing
    is applied to it. Returns (charge id, entry id)."""
    entry_id = insert_entry(books, due_date, 2, kind="assessment")
    insert_line(
        books, entry_id, 1, "assessments_receivable", amount_cents, unit_id=unit_id
    )
    insert_line(books, entry_id, 2, "operating_assessment_revenue", -amount_cents)
    charge_id = insert_charge(
        books, unit_id, entry_id, due_date, amount_cents, **columns
    )
    return charge_id, entry_id


def raw_payment(
    books: Books, unit_id: UUID, received_date: str, amount_cents: int, **columns: Any
) -> tuple[UUID, UUID]:
    """A sound payment applied to nothing, written by raw SQL: the entry
    record_owner_payment would post for a payment that is all prepaid, and
    the payment row that points at it. Returns (payment id, entry id)."""
    entry_id = insert_entry(books, received_date, 2, kind="owner_payment")
    insert_line(books, entry_id, 1, "operating_cash", amount_cents)
    insert_line(
        books, entry_id, 2, "prepaid_assessments", -amount_cents, unit_id=unit_id
    )
    payment_id = insert_payment(
        books, unit_id, entry_id, received_date, amount_cents, **columns
    )
    return payment_id, entry_id


def raw_bill(
    books: Books,
    vendor_id: UUID,
    invoice_date: str,
    amount_cents: int,
    role: str = "expense_landscaping",
) -> tuple[UUID, UUID]:
    """A sound bill written by raw SQL: the entry record_vendor_invoice would
    post and the bill row that points at it. Returns (bill id, entry id)."""
    payable = (
        "operating_payable"
        if books.accounts[role].fund_id == books.accounts["operating_payable"].fund_id
        else "reserve_payable"
    )
    entry_id = insert_entry(books, invoice_date, 2, kind="vendor_invoice")
    insert_line(books, entry_id, 1, role, amount_cents)
    insert_line(books, entry_id, 2, payable, -amount_cents, vendor_id=vendor_id)
    bill_id = insert_bill(books, vendor_id, entry_id, invoice_date, amount_cents, role)
    return bill_id, entry_id
