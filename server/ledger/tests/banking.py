"""Test support for the bank's side of the ledger: payload builders, the
seven bank commands as a test calls them, what is stored, and bank rows
written by raw SQL around the commands.

Not a test module.
"""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from django.db.models import Sum

from actions.actor import Actor
from actions.tests.world import World
from conftest import executed
from ledger.models import BankLine, BankMatch, BankReconciliation, JournalLine
from ledger.tests.books import Books, new_books, run_sql
from ledger.tests.documents import payment_payload
from ledger.tests.payments import approve, new_bill, pay_bill

BANK_TABLES = (
    "bank_account",
    "bank_statement",
    "bank_line",
    "bank_match",
    "bank_reconciliation",
)

# One line of a statement as a test writes it: (posted date, kind, amount in
# cents, reference). The direction is the one of the kind; a transfer says
# its own with a fifth item.
StatementLine = tuple[Any, ...]

_DIRECTIONS = {
    "deposit": "in",
    "interest": "in",
    "check": "out",
    "ach": "out",
    "fee": "out",
}


# --- Payloads and calls ------------------------------------------------------


def line_payload(
    posted_date: str,
    kind: str,
    amount_cents: Any,
    reference: str,
    direction: str | None = None,
    description: str | None = None,
) -> dict[str, Any]:
    """One line of an import_bank_statement payload. The direction is the
    one of the kind unless the test names one; a transfer must name one."""
    return {
        "posted_date": posted_date,
        "kind": kind,
        "direction": direction or _DIRECTIONS[kind],
        "amount_cents": amount_cents,
        "reference": reference,
        "description": description or f"{kind} {reference}",
    }


def statement_payload(
    bank_account_id: UUID | str,
    period: str,
    opening_cents: Any,
    lines: list[StatementLine],
    closing_cents: Any = None,
) -> dict[str, Any]:
    """An import_bank_statement payload. The closing balance is the opening
    balance plus what the lines bring in, less what they take out, unless
    the test names one."""
    payload_lines = [line_payload(*line) for line in lines]
    if closing_cents is None:
        closing_cents = opening_cents + sum(
            line["amount_cents"] if line["direction"] == "in" else -line["amount_cents"]
            for line in payload_lines
        )
    return {
        "bank_account_id": str(bank_account_id),
        "period": period,
        "opening_balance_cents": opening_cents,
        "closing_balance_cents": closing_cents,
        "lines": payload_lines,
    }


def open_payload(
    books: Books,
    role: str = "operating_cash",
    opening_cents: Any = 0,
    opened_on: str = "2025-01-01",
    name: str | None = None,
) -> dict[str, Any]:
    return {
        "association_id": str(books.association_id),
        "account_role": role,
        "name": name or f"Bank account behind {role}",
        "opened_on": opened_on,
        "opening_balance_cents": opening_cents,
    }


def open_account(
    actor: Actor, books: Books, role: str = "operating_cash", opening_cents: int = 0
) -> UUID:
    """Run open_bank_account, which must succeed, and return the account's
    id."""
    result = executed(
        "open_bank_account", open_payload(books, role, opening_cents), actor
    )
    return UUID(result["bank_account_id"])


def import_statement(
    actor: Actor,
    bank_account_id: UUID,
    period: str,
    opening_cents: int,
    lines: list[StatementLine],
) -> UUID:
    """Run import_bank_statement, which must succeed, and return the
    statement's id."""
    result = executed(
        "import_bank_statement",
        statement_payload(bank_account_id, period, opening_cents, lines),
        actor,
    )
    assert result["line_count"] == len(lines)
    return UUID(result["statement_id"])


def match_statement(actor: Actor, statement_id: UUID) -> dict[str, Any]:
    """Run match_bank_statement, which must succeed, and return its result."""
    return executed("match_bank_statement", {"statement_id": str(statement_id)}, actor)


def match_line_payload(
    bank_line_id: UUID, journal_line_ids: list[UUID]
) -> dict[str, Any]:
    return {
        "bank_line_id": str(bank_line_id),
        "journal_line_ids": [str(line_id) for line_id in journal_line_ids],
    }


def match_line(
    actor: Actor, bank_line_id: UUID, journal_line_ids: list[UUID]
) -> dict[str, Any]:
    """Run match_bank_line, which must succeed, and return its result."""
    return executed(
        "match_bank_line", match_line_payload(bank_line_id, journal_line_ids), actor
    )


def record_item(actor: Actor, bank_line_id: UUID) -> UUID:
    """Run record_bank_item, which must succeed, and return the entry's id."""
    result = executed("record_bank_item", {"bank_line_id": str(bank_line_id)}, actor)
    return UUID(result["entry_id"])


def transfer_payload(
    books: Books, transfer_date: str, amount_cents: Any
) -> dict[str, Any]:
    return {
        "association_id": str(books.association_id),
        "transfer_date": transfer_date,
        "amount_cents": amount_cents,
    }


def transfer(actor: Actor, books: Books, transfer_date: str, amount_cents: int) -> UUID:
    """Run transfer_between_funds, which must succeed, and return the
    entry's id."""
    result = executed(
        "transfer_between_funds",
        transfer_payload(books, transfer_date, amount_cents),
        actor,
    )
    return UUID(result["entry_id"])


def reconcile(actor: Actor, statement_id: UUID) -> dict[str, Any]:
    """Run reconcile_bank_account, which must succeed, and return its
    result."""
    return executed(
        "reconcile_bank_account", {"statement_id": str(statement_id)}, actor
    )


# --- What is stored ----------------------------------------------------------


def bank_rows(association_id: UUID) -> dict[str, list[tuple[Any, ...]]]:
    """Every row of the five bank tables of an association, as stored."""
    return {
        table: run_sql(
            f"SELECT * FROM {table} WHERE association_id = %s ORDER BY id",
            [association_id],
        )
        for table in BANK_TABLES
    }


def lines_of(statement_id: UUID) -> list[BankLine]:
    """The lines of a statement, in line order."""
    return list(BankLine.objects.filter(statement_id=statement_id).order_by("line_no"))


def line_ids(statement_id: UUID) -> list[UUID]:
    """The ids of a statement's lines, in line order."""
    return [line.id for line in lines_of(statement_id)]


def cash_line(entry_id: UUID | str, role: str = "operating_cash") -> UUID:
    """The id of an entry's one line on the account with `role`."""
    line_id: UUID = JournalLine.objects.values_list("id", flat=True).get(
        entry_id=UUID(str(entry_id)), account__role=role
    )
    return line_id


def matched_to(bank_line_id: UUID) -> set[UUID]:
    """The journal lines a bank line is matched to."""
    return set(
        BankMatch.objects.filter(bank_line_id=bank_line_id).values_list(
            "journal_line_id", flat=True
        )
    )


def matches_of(statement_id: UUID) -> dict[int, set[UUID]]:
    """For each line of a statement, by line number, the journal lines it is
    matched to: an empty set for a line with no match."""
    return {line.line_no: matched_to(line.id) for line in lines_of(statement_id)}


def reconciliations_of(statement_id: UUID) -> list[tuple[int, int, int, int]]:
    """The four figures of each reconciliation of a statement, oldest
    first."""
    return list(
        BankReconciliation.objects.filter(statement_id=statement_id)
        .order_by("id")
        .values_list(
            "statement_closing_cents",
            "ledger_balance_cents",
            "deposits_in_transit_cents",
            "outstanding_payments_cents",
        )
    )


def cash_balance(books: Books, role: str, as_of: str) -> int:
    """The signed balance of a cash account as of a date."""
    total = JournalLine.objects.filter(
        association_id=books.association_id,
        account_id=books.accounts[role].id,
        entry__entry_date__lte=as_of,
    ).aggregate(total=Sum("amount_cents"))["total"]
    return int(total or 0)


# --- The books of L7-9 --------------------------------------------------------


@dataclass(frozen=True)
class TwoMonths:
    """The books of L7-9, with every figure written out by hand.

    An operating account opens with 100,000. In January the books hold
    owner payments of 30,000 on the 10th, by check, and 20,000 on the 31st,
    by bank transfer, a check of 12,500 issued on the 20th and a check of
    7,000 issued on the 30th. January's statement shows a deposit of 30,000
    on the 11th, the first check on the 24th and a fee of 1,500 on the
    31st, and closes at 116,000.
    """

    books: Books
    unit_id: UUID
    bank_account_id: UUID
    january: UUID
    # The entries of the two owner payments and of the two checks.
    first_deposit_entry: UUID
    second_deposit_entry: UUID
    first_check_entry: UUID
    second_check_entry: UUID


# January's statement of the books of L7-9, and February's, which shows the
# second deposit on the 2nd and the second check on the 5th and closes at
# 129,000.
JANUARY_LINES: list[StatementLine] = [
    ("2025-01-11", "deposit", 30_000, "DEP-check-2025-01-10"),
    ("2025-01-24", "check", 12_500, "1001"),
    ("2025-01-31", "fee", 1_500, "FEE-2025-01"),
]
FEBRUARY_LINES: list[StatementLine] = [
    ("2025-02-02", "deposit", 20_000, "DEP-ach-2025-01-31"),
    ("2025-02-05", "check", 7_000, "1002"),
]
# The four figures of each month's reconciliation: statement closing, the
# books' balance, deposits in transit, outstanding payments.
JANUARY_FIGURES = (116_000, 129_000, 20_000, 7_000)
FEBRUARY_FIGURES = (129_000, 129_000, 0, 0)


def two_months(world: World) -> TwoMonths:
    """The books of L7-9 with January's statement taken in: nothing is
    matched yet and the fee is not recorded."""
    admin = world.admin
    books = new_books(admin, operating=100_000)
    bank_account_id = open_account(admin, books, "operating_cash", 100_000)
    unit_id = world.fresh_unit(books.association_id)
    first_deposit = executed(
        "record_owner_payment",
        payment_payload(unit_id, "2025-01-10", 30_000, "check"),
        admin,
    )
    second_deposit = executed(
        "record_owner_payment",
        payment_payload(unit_id, "2025-01-31", 20_000, "ach"),
        admin,
    )
    checks = []
    for amount_cents, paid_date, number in (
        (12_500, "2025-01-20", 1001),
        (7_000, "2025-01-30", 1002),
    ):
        bill_id = new_bill(
            admin, books, world.company.vendor_id, amount_cents, "2025-01-05"
        )
        approve(world.actors["manager"], bill_id, "2025-01-06")
        checks.append(
            pay_bill(admin, bill_id, paid_date, amount_cents, check_number=number)
        )
    january = import_statement(
        admin, bank_account_id, "2025-01", 100_000, JANUARY_LINES
    )
    return TwoMonths(
        books=books,
        unit_id=unit_id,
        bank_account_id=bank_account_id,
        january=january,
        first_deposit_entry=UUID(first_deposit["entry_id"]),
        second_deposit_entry=UUID(second_deposit["entry_id"]),
        first_check_entry=UUID(checks[0]["entry_id"]),
        second_check_entry=UUID(checks[1]["entry_id"]),
    )


def reconcile_january(actor: Actor, months: TwoMonths) -> dict[str, Any]:
    """Match January's statement of the books of L7-9, record its fee and
    reconcile it. Returns the reconciliation's result."""
    matched = match_statement(actor, months.january)
    assert matched == {"matched": 2, "unmatched": 1}
    record_item(actor, line_ids(months.january)[2])
    return reconcile(actor, months.january)


def reconcile_february(actor: Actor, months: TwoMonths) -> tuple[UUID, dict[str, Any]]:
    """Take in February's statement of the books of L7-9, match it and
    reconcile it. Returns the statement's id and the reconciliation's
    result."""
    february = import_statement(
        actor, months.bank_account_id, "2025-02", 116_000, FEBRUARY_LINES
    )
    assert match_statement(actor, february) == {"matched": 2, "unmatched": 0}
    return february, reconcile(actor, february)


# --- Bank rows written by raw SQL, around the commands -----------------------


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


def insert_bank_account(
    books: Books,
    role: str = "operating_cash",
    opening_cents: int = 0,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    """Insert a bank_account row by raw SQL, behind the cash account with
    `role`, opened on the first day of 2025. `columns` overrides any
    column."""
    return _insert(
        "bank_account",
        {
            "company_id": books.company_id,
            "association_id": books.association_id,
            "cash_account_id": books.accounts[role].id,
            "name": f"Raw account behind {role}",
            "opened_on": "2025-01-01",
            "opening_balance_cents": opening_cents,
            **columns,
        },
        using,
    )


def insert_statement(
    books: Books,
    bank_account_id: UUID,
    period: str,
    opening_cents: int,
    closing_cents: int,
    line_count: int = 0,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    """Insert a bank_statement row by raw SQL, with no line."""
    return _insert(
        "bank_statement",
        {
            "company_id": books.company_id,
            "association_id": books.association_id,
            "bank_account_id": bank_account_id,
            "period_id": books.periods[period].id,
            "opening_balance_cents": opening_cents,
            "closing_balance_cents": closing_cents,
            "line_count": line_count,
            **columns,
        },
        using,
    )


def insert_bank_line(
    books: Books,
    statement_id: UUID,
    line_no: int,
    posted_date: str,
    kind: str,
    amount_cents: int,
    reference: str = "RAW",
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    """Insert a bank_line row by raw SQL, going the way of its kind unless
    `columns` names a direction."""
    return _insert(
        "bank_line",
        {
            "company_id": books.company_id,
            "association_id": books.association_id,
            "statement_id": statement_id,
            "line_no": line_no,
            "posted_date": posted_date,
            "kind": kind,
            "direction": _DIRECTIONS.get(kind, "out"),
            "amount_cents": amount_cents,
            "reference": reference,
            "description": f"Raw {kind}",
            **columns,
        },
        using,
    )


def insert_match(
    books: Books,
    bank_line_id: UUID,
    journal_line_id: UUID,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    """Insert a bank_match row by raw SQL."""
    return _insert(
        "bank_match",
        {
            "company_id": books.company_id,
            "association_id": books.association_id,
            "bank_line_id": bank_line_id,
            "journal_line_id": journal_line_id,
            **columns,
        },
        using,
    )


def insert_reconciliation(
    books: Books,
    statement_id: UUID,
    figures: tuple[int, int, int, int],
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    """Insert a bank_reconciliation row by raw SQL with the four figures
    (statement closing, ledger balance, deposits in transit, outstanding
    payments), reconciled by the system actor."""
    closing, ledger, in_transit, outstanding = figures
    return _insert(
        "bank_reconciliation",
        {
            "company_id": books.company_id,
            "association_id": books.association_id,
            "statement_id": statement_id,
            "statement_closing_cents": closing,
            "ledger_balance_cents": ledger,
            "deposits_in_transit_cents": in_transit,
            "outstanding_payments_cents": outstanding,
            "reconciled_by_type": "system",
            "reconciled_by_id": None,
            **columns,
        },
        using,
    )
