"""Test support for the approval and the payment of a vendor's bill: payload
builders, the two commands as a test calls them, what is stored, and
approvals and payments written by raw SQL around the commands.

Not a test module.
"""

import itertools
from typing import Any
from uuid import UUID, uuid4

from django.db.models import Sum

from actions.actor import Actor
from conftest import executed
from ledger.models import JournalLine, VendorBillApproval, VendorPayment
from ledger.tests.books import Books, insert_entry, insert_line, run_sql
from ledger.tests.documents import invoice

PAYMENT_TABLES = ("vendor_bill_approval", "vendor_payment")

# A date after every period of the test books, so that an approval dated
# today by the database is in scope as well.
FAR_FUTURE = "2099-12-31"

# Check numbers no test writes out by hand.
_check_numbers = itertools.count(700_001)


def next_check_number() -> int:
    """A check number no earlier call returned."""
    return next(_check_numbers)


# --- Payloads and calls ------------------------------------------------------


def approve_payload(bill_id: UUID | str, approved_on: Any = None) -> dict[str, Any]:
    """An approve_vendor_bill payload. With no date the field is left out."""
    payload: dict[str, Any] = {"bill_id": str(bill_id)}
    if approved_on is not None:
        payload["approved_on"] = approved_on
    return payload


def pay_payload(
    bill_id: UUID | str,
    paid_date: str,
    amount_cents: Any,
    method: str = "check",
    check_number: Any = None,
    reference: Any = None,
) -> dict[str, Any]:
    """A pay_vendor_bill payload: by check under a number no other call
    used, or by bank transfer under a reference no other call used, unless
    the test names one. The field of the other method is left out."""
    payload: dict[str, Any] = {
        "bill_id": str(bill_id),
        "paid_date": paid_date,
        "amount_cents": amount_cents,
        "method": method,
    }
    if method == "check":
        payload["check_number"] = (
            next_check_number() if check_number is None else check_number
        )
    else:
        payload["reference"] = (
            f"ACH-{uuid4().hex[:12]}" if reference is None else reference
        )
    return payload


def new_bill(
    actor: Actor,
    books: Books,
    vendor_id: UUID,
    amount_cents: int = 12_500,
    invoice_date: str = "2025-03-10",
    role: str = "expense_landscaping",
) -> UUID:
    """Record a vendor invoice, which must succeed, and return the bill's id."""
    return UUID(
        invoice(actor, books, vendor_id, role, invoice_date, amount_cents)["bill_id"]
    )


def approve(actor: Actor, bill_id: UUID, approved_on: str) -> dict[str, Any]:
    """Run approve_vendor_bill, which must succeed, and return its result."""
    return executed("approve_vendor_bill", approve_payload(bill_id, approved_on), actor)


def pay_bill(
    actor: Actor, bill_id: UUID, paid_date: str, amount_cents: int, **method: Any
) -> dict[str, Any]:
    """Run pay_vendor_bill, which must succeed, and return its result."""
    return executed(
        "pay_vendor_bill",
        pay_payload(bill_id, paid_date, amount_cents, **method),
        actor,
    )


# --- What is stored ----------------------------------------------------------


def payment_rows(association_id: UUID) -> dict[str, list[tuple[Any, ...]]]:
    """Every approval and every payment of an association's bills, as stored."""
    return {
        table: run_sql(
            f"SELECT * FROM {table} WHERE association_id = %s ORDER BY id",
            [association_id],
        )
        for table in PAYMENT_TABLES
    }


def approval_of(bill_id: UUID) -> VendorBillApproval:
    """The approval of a bill, which must have exactly one."""
    return VendorBillApproval.objects.get(bill_id=bill_id)


def payment_of(bill_id: UUID) -> VendorPayment:
    """The payment of a bill, which must have exactly one."""
    return VendorPayment.objects.get(bill_id=bill_id)


def balance(books: Books, role: str, as_of: str, vendor_id: UUID | None = None) -> int:
    """The signed balance of the account with `role` as of a date, over all
    its lines or over one vendor's: positive is a debit balance."""
    lines = JournalLine.objects.filter(
        association_id=books.association_id,
        account_id=books.accounts[role].id,
        entry__entry_date__lte=as_of,
    )
    if vendor_id is not None:
        lines = lines.filter(vendor_id=vendor_id)
    return int(lines.aggregate(total=Sum("amount_cents"))["total"] or 0)


# --- Approvals and payments written by raw SQL, around the commands ----------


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


def insert_approval(
    books: Books,
    bill_id: UUID,
    approved_on: str,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    """Insert a vendor_bill_approval row by raw SQL, approved by the system
    actor unless `columns` says otherwise. `columns` overrides any column."""
    return _insert(
        "vendor_bill_approval",
        {
            "company_id": books.company_id,
            "association_id": books.association_id,
            "bill_id": bill_id,
            "approved_on": approved_on,
            "approved_by_type": "system",
            "approved_by_id": None,
            **columns,
        },
        using,
    )


def insert_vendor_payment(
    books: Books,
    bill_id: UUID,
    vendor_id: UUID,
    entry_id: UUID,
    paid_date: str,
    amount_cents: int,
    cash_role: str = "operating_cash",
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    """Insert a vendor_payment row by raw SQL: by check, from the account
    with `cash_role`, paid by the staff member or agent `paid_by_id` if
    `columns` names one and by the system actor if not. `columns` overrides
    any column."""
    row: dict[str, Any] = {
        "company_id": books.company_id,
        "association_id": books.association_id,
        "bill_id": bill_id,
        "vendor_id": vendor_id,
        "paid_date": paid_date,
        "amount_cents": amount_cents,
        "method": "check",
        "check_number": next_check_number(),
        "reference": None,
        "cash_account_id": books.accounts[cash_role].id,
        "entry_id": entry_id,
        "paid_by_type": "system",
        "paid_by_id": None,
        **columns,
    }
    return _insert("vendor_payment", row, using)


def raw_payment_entry(
    books: Books,
    vendor_id: UUID,
    paid_date: str,
    amount_cents: int,
    fund: str = "operating",
    using: str = "default",
) -> UUID:
    """The entry pay_vendor_bill would post for a payment from the cash
    account of `fund`, written by raw SQL. Returns the entry's id."""
    entry_id = insert_entry(books, paid_date, 2, using, kind="vendor_payment")
    insert_line(
        books, entry_id, 1, f"{fund}_payable", amount_cents, using, vendor_id=vendor_id
    )
    insert_line(books, entry_id, 2, f"{fund}_cash", -amount_cents, using)
    return entry_id


def raw_vendor_payment(
    books: Books,
    bill_id: UUID,
    vendor_id: UUID,
    paid_date: str,
    amount_cents: int,
    fund: str = "operating",
    **columns: Any,
) -> tuple[UUID, UUID]:
    """A payment written by raw SQL as pay_vendor_bill would write it: the
    entry, and the payment row that points at it. Whether it is sound
    depends on the bill and its approval. Returns (payment id, entry id)."""
    entry_id = raw_payment_entry(books, vendor_id, paid_date, amount_cents, fund)
    payment_id = insert_vendor_payment(
        books,
        bill_id,
        vendor_id,
        entry_id,
        paid_date,
        amount_cents,
        f"{fund}_cash",
        **columns,
    )
    return payment_id, entry_id
