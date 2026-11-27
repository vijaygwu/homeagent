"""Test support for board packets: the command as a test calls it, what is
stored, the summary worked out again by the spec's rules, books of two
closed months whose figures the tests write out by hand, and packets
written by raw SQL around the command.

Not a test module.
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

from actions.actor import Actor
from actions.tests.world import World
from conftest import executed
from ledger.tests.banking import (
    import_statement,
    match_statement,
    open_account,
    reconcile,
)
from ledger.tests.books import Books, new_books, run_sql
from ledger.tests.budgeting import adopt, equal_months
from ledger.tests.closing import close
from ledger.tests.documents import bill, invoice_payload, pay
from ledger.tests.payments import approve, pay_bill
from packets.models import BoardPacket

REPO_ROOT = Path(__file__).resolve().parents[3]
# The tracked answer of the packet endpoint for a hand-written packet of
# content_version 1, which a server test and a page test both read.
SAMPLE_FILE = REPO_ROOT / "web" / "src" / "pages" / "board-packet-v1.sample.json"

# The eight keys of a packet's content, written out here and not imported.
CONTENT_KEYS = {
    "balance_sheet",
    "income_statement",
    "receivables_aging",
    "payables_aging",
    "cash_accounts",
    "bank_accounts",
    "payments",
    "summary",
}
# The roles `CASH_ROLES` gives the two funds, written out here as well.
CASH_ROLE_OF_FUND = {"operating": "operating_cash", "reserve": "reserve_cash"}

# A payload key that is left out, where None would send a null.
LEFT_OUT: Any = object()


def as_json(value: Any) -> Any:
    """A body as the API writes it: every id and every date as text."""
    return json.loads(json.dumps(value, default=str))


def read_sample() -> dict[str, Any]:
    """The tracked sample: a whole answer of the packet endpoint."""
    sample: dict[str, Any] = json.loads(SAMPLE_FILE.read_bytes())
    return sample


# --- Payloads and calls ------------------------------------------------------


def packet_payload(
    association_id: UUID | str, period: str = "2025-02", note: Any = LEFT_OUT
) -> dict[str, Any]:
    """A make_board_packet payload. With no note the key is left out."""
    payload: dict[str, Any] = {"association_id": str(association_id), "period": period}
    if note is not LEFT_OUT:
        payload["note"] = note
    return payload


def make_packet(
    actor: Actor, association_id: UUID, period: str = "2025-02", note: Any = LEFT_OUT
) -> BoardPacket:
    """Run make_board_packet, which must succeed, and return the stored
    packet."""
    result = executed(
        "make_board_packet", packet_payload(association_id, period, note), actor
    )
    assert set(result) == {"board_packet_id", "version"}
    packet = BoardPacket.objects.get(pk=result["board_packet_id"])
    assert packet.version == result["version"]
    return packet


# --- What is stored ----------------------------------------------------------


def packet_rows(association_id: UUID | None = None) -> list[tuple[Any, ...]]:
    """Every board packet as stored, with its content as the text the
    database holds: of one association, or of the company that is set."""
    where = "" if association_id is None else " WHERE association_id = %s"
    params = [] if association_id is None else [association_id]
    return run_sql(
        "SELECT id, created_at, company_id, association_id, period_id, version, "
        "note, content_version, content::text, made_by_type, made_by_id "
        f"FROM board_packet{where} ORDER BY id",
        params,
    )


def fund_of(funds: list[dict[str, Any]], code: str) -> dict[str, Any]:
    """The item with that fund code in a list of funds."""
    (fund,) = [fund for fund in funds if fund["code"] == code]
    return fund


def expected_summary(content: dict[str, Any]) -> dict[str, Any]:
    """The summary of a packet, worked out here from the other seven keys
    of its content by the rules of the spec's section "The content", and
    not by the code under test."""
    sheet = content["balance_sheet"]
    income = content["income_statement"]
    cash_code = {
        item["fund"]["code"]: item["account"]["code"]
        for item in content["cash_accounts"]
    }
    funds = []
    for fund in sheet["funds"]:
        (cash,) = [
            account["amount_cents"]
            for account in fund["assets"]
            if account["code"] == cash_code[fund["code"]]
        ]
        result = fund_of(income["funds"], fund["code"])["net"]
        funds.append(
            {
                "code": fund["code"],
                "name": fund["name"],
                "cash_cents": cash,
                "net_income_month_cents": result["month_actual_cents"],
                "net_income_ytd_cents": result["ytd_actual_cents"],
                "budget_net_ytd_cents": (
                    None if income["budget"] is None else result["ytd_budget_cents"]
                ),
                "fund_balance_cents": fund["fund_balance"]["end_cents"],
            }
        )
    owners = content["receivables_aging"]
    vendor_ids = set()
    owed = over_90 = 0
    for fund in content["payables_aging"]["funds"]:
        vendor_ids |= {item["vendor"]["id"] for item in fund["items"]}
        owed += fund["totals"]["owed_cents"]
        over_90 += fund["totals"]["days_over_90_cents"]
    return {
        "funds": funds,
        "owners": {
            "units_owing": owners["units_owing"],
            "owed_cents": owners["totals"]["owed_cents"],
            "over_90_cents": owners["totals"]["days_over_90_cents"],
            "units_in_credit": owners["units_in_credit"],
            "prepaid_cents": owners["totals"]["prepaid_cents"],
        },
        "vendors": {
            "vendors_owed": len(vendor_ids),
            "owed_cents": owed,
            "over_90_cents": over_90,
        },
        "payments": {
            "count": len(content["payments"]),
            "total_cents": sum(item["amount_cents"] for item in content["payments"]),
        },
        "bank": {"accounts": len(content["bank_accounts"])},
    }


# --- Books of two closed months ----------------------------------------------


@dataclass(frozen=True)
class PacketBooks:
    """The books of `packet_books`: see there."""

    books: Books
    # The unit that owes at the end of February, and the unit in credit.
    owing_unit: UUID
    credit_unit: UUID
    # By the short name the builder gives each: `alder`, the fixture's
    # vendor; `zeta`; `beta`, owed in both funds; `alpha`, paid in March.
    vendors: dict[str, UUID]
    # The bank account behind each cash account, by the fund's code, and
    # the statement of each for January and for February.
    bank_accounts: dict[str, UUID]
    statements: dict[tuple[str, str], UUID]

    @property
    def association_id(self) -> UUID:
        return self.books.association_id


def _vendor(world: World, name: str, trade: str) -> UUID:
    return UUID(
        executed("create_vendor", {"name": name, "trade": trade}, world.admin)[
            "vendor_id"
        ]
    )


def _bill(
    world: World,
    books: Books,
    vendor_id: UUID,
    role: str,
    invoice_date: str,
    amount_cents: int,
    invoice_number: str,
    approved_on: str | None = None,
) -> UUID:
    """Record a vendor invoice under that number and, with a date, have the
    manager approve it. Returns the bill's id."""
    bill_id = UUID(
        executed(
            "record_vendor_invoice",
            invoice_payload(
                books, vendor_id, role, invoice_date, amount_cents, invoice_number
            ),
            world.admin,
        )["bill_id"]
    )
    if approved_on is not None:
        approve(world.actors["manager"], bill_id, approved_on)
    return bill_id


def packet_books(
    world: World, third_payment: bool = False, budget: bool = True
) -> PacketBooks:
    """A new association with January and February 2025 closed, each with
    both bank accounts reconciled, and one payment already made in March.

    It opens with 500,000 cents of operating cash and 300,000 of reserve
    cash, a bank account behind each, and two units, each billed 30,000 a
    month, 6,000 of it for the reserve fund.

    January. Both units pay their 30,000, on the 10th and the 12th. An
    Alder invoice of 4,000 for landscaping, AL-001, is paid on the 20th by
    check 1001, which the bank shows on the 22nd. The operating statement
    closes at 556,000 and the reserve statement at 300,000.

    February, the month the tests make a packet for. The first unit pays
    5,000 on the 28th, which reaches the bank in March, and so owes 25,000.
    The second pays 75,000 on the 10th and is 45,000 in credit. Four
    invoices are recorded and stay unpaid at the month's end: Beta's BE-001
    of 1,200 for landscaping and Alpha's AP-001 of 800 for plumbing in the
    operating fund, and Beta's BE-002 of 3,300 for painting in the reserve
    fund, so Beta is owed in both funds. Two are paid on the 15th: Zeta's
    ZR-001 of 9,000 for roofing, by check 2001 from the reserve account,
    which the bank has not seen by the month's end, and then Alder's AL-200
    of 2,500 for plumbing, by the bank transfer ACH-FEB-1, which the bank
    shows on the 16th. With `third_payment`, Alder's AL-100 of 1,700 for
    the pool is paid on the 15th as well, last of the three, by check 1002,
    which the bank shows on the 20th. The operating statement closes at
    628,500, or 626,800 with the third payment, and the reserve statement
    at 300,000.

    So in February the operating fund earns 48,000 and spends 4,500, or
    6,200, and the reserve fund earns 12,000 and spends 12,300: a loss of
    300. The books' cash at the month's end is 633,500, or 631,800, and
    291,000.

    March. Alpha's AP-001 is paid on the 5th by check 1003.

    With `budget`, a budget for 2025 is adopted: 50,000 a month of
    assessments and 5,000 of landscaping in the operating fund, 12,000 of
    reserve assessments and 10,000 of roofing in the reserve fund.
    """
    admin = world.admin
    books = new_books(admin, operating=500_000, reserve=300_000)
    accounts = {
        "operating": open_account(admin, books, "operating_cash", 500_000),
        "reserve": open_account(admin, books, "reserve_cash", 300_000),
    }
    owing_unit = world.fresh_unit(books.association_id)
    credit_unit = world.fresh_unit(books.association_id)
    number = world.number()
    vendors = {
        "alder": world.company.vendor_id,
        # Made in an order that is not the order of their names.
        "zeta": _vendor(world, f"Zeta Roofing {number}", "roofing"),
        "beta": _vendor(world, f"Beta Services {number}", "landscaping"),
        "alpha": _vendor(world, f"Alpha Plumbing {number}", "plumbing"),
    }

    # January.
    for unit_id, paid_on in ((owing_unit, "2025-01-10"), (credit_unit, "2025-01-12")):
        bill(admin, unit_id, "2025-01", "2025-01-01", 30_000, 6_000)
        pay(admin, unit_id, paid_on, 30_000)
    first = _bill(
        world,
        books,
        vendors["alder"],
        "expense_landscaping",
        "2025-01-05",
        4_000,
        "AL-001",
        "2025-01-06",
    )
    pay_bill(admin, first, "2025-01-20", 4_000, check_number=1001)
    statements = {
        ("operating", "2025-01"): import_statement(
            admin,
            accounts["operating"],
            "2025-01",
            500_000,
            [
                ("2025-01-11", "deposit", 30_000, "DEP-ach-2025-01-10"),
                ("2025-01-13", "deposit", 30_000, "DEP-ach-2025-01-12"),
                ("2025-01-22", "check", 4_000, "1001"),
            ],
        ),
        ("reserve", "2025-01"): import_statement(
            admin, accounts["reserve"], "2025-01", 300_000, []
        ),
    }
    for fund in ("operating", "reserve"):
        match_statement(admin, statements[(fund, "2025-01")])
        reconcile(admin, statements[(fund, "2025-01")])
    close(admin, books.association_id, "2025-01")

    # February.
    for unit_id in (owing_unit, credit_unit):
        bill(admin, unit_id, "2025-02", "2025-02-01", 30_000, 6_000)
    pay(admin, credit_unit, "2025-02-10", 75_000)
    pay(admin, owing_unit, "2025-02-28", 5_000)
    plumbing = _bill(
        world,
        books,
        vendors["alder"],
        "expense_plumbing",
        "2025-02-03",
        2_500,
        "AL-200",
        "2025-02-04",
    )
    roofing = _bill(
        world,
        books,
        vendors["zeta"],
        "expense_roofing",
        "2025-02-05",
        9_000,
        "ZR-001",
        "2025-02-06",
    )
    _bill(
        world,
        books,
        vendors["beta"],
        "expense_landscaping",
        "2025-02-20",
        1_200,
        "BE-001",
    )
    _bill(
        world, books, vendors["beta"], "expense_painting", "2025-02-21", 3_300, "BE-002"
    )
    later = _bill(
        world,
        books,
        vendors["alpha"],
        "expense_plumbing",
        "2025-02-25",
        800,
        "AP-001",
        "2025-02-26",
    )
    # Zeta is paid before Alder, so the order of the payments' ids is not
    # the order of the vendors' names.
    pay_bill(admin, roofing, "2025-02-15", 9_000, check_number=2001)
    pay_bill(admin, plumbing, "2025-02-15", 2_500, method="ach", reference="ACH-FEB-1")
    operating_lines: list[tuple[Any, ...]] = [
        ("2025-02-11", "deposit", 75_000, "DEP-ach-2025-02-10"),
        ("2025-02-16", "ach", 2_500, "ACH-FEB-1"),
    ]
    if third_payment:
        # Paid last, under an invoice number that sorts before AL-200.
        pool = _bill(
            world,
            books,
            vendors["alder"],
            "expense_pool",
            "2025-02-07",
            1_700,
            "AL-100",
            "2025-02-08",
        )
        pay_bill(admin, pool, "2025-02-15", 1_700, check_number=1002)
        operating_lines.append(("2025-02-20", "check", 1_700, "1002"))
    statements[("operating", "2025-02")] = import_statement(
        admin, accounts["operating"], "2025-02", 556_000, operating_lines
    )
    statements[("reserve", "2025-02")] = import_statement(
        admin, accounts["reserve"], "2025-02", 300_000, []
    )
    for fund in ("operating", "reserve"):
        match_statement(admin, statements[(fund, "2025-02")])
        reconcile(admin, statements[(fund, "2025-02")])
    close(admin, books.association_id, "2025-02")

    # March, which stays open.
    pay_bill(admin, later, "2025-03-05", 800, check_number=1003)

    if budget:
        adopt_packet_budget(admin, books)
    return PacketBooks(books, owing_unit, credit_unit, vendors, accounts, statements)


def adopt_packet_budget(actor: Actor, books: Books) -> UUID:
    """Adopt the budget for 2025 that `packet_books` describes."""
    return adopt(
        actor,
        books,
        "2025-01",
        operating_assessment_revenue=equal_months(50_000),
        expense_landscaping=equal_months(5_000),
        reserve_assessment_revenue=equal_months(12_000),
        expense_roofing=equal_months(10_000),
    )


def cash_only_books(world: World, operating: int, reserve: int) -> Books:
    """A new association with opening cash and no bank account, no unit and
    no vendor, whose January is closed: a month closes without a
    reconciliation when there is no bank account."""
    books = new_books(world.admin, operating=operating, reserve=reserve)
    close(world.admin, books.association_id, "2025-01")
    return books


def one_bank_books(world: World) -> tuple[Books, UUID]:
    """A new association with 70,000 cents of operating cash and no reserve
    cash, a bank account behind the reserve cash alone, whose statement of
    January shows 400 of interest, and January closed. Returns its books
    and the bank account."""
    admin = world.admin
    books = new_books(admin, operating=70_000)
    account = open_account(admin, books, "reserve_cash", 0)
    statement = import_statement(
        admin, account, "2025-01", 0, [("2025-01-31", "interest", 400, "INT-2025-01")]
    )
    assert match_statement(admin, statement) == {"matched": 0, "unmatched": 1}
    (line_id,) = run_sql(
        "SELECT id FROM bank_line WHERE statement_id = %s", [statement]
    )[0]
    executed("record_bank_item", {"bank_line_id": str(line_id)}, admin)
    reconcile(admin, statement)
    close(admin, books.association_id, "2025-01")
    return books, account


# --- Packets written by raw SQL, around the command ---------------------------


def insert_packet(
    books: Books,
    period: str,
    version: int = 1,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    """Insert a board_packet row by raw SQL: for the month `period` of the
    books, made by the system actor with no note and an empty object as its
    content, unless `columns` says otherwise. `content` is given as JSON
    text. `columns` overrides any column."""
    row: dict[str, Any] = {
        "company_id": books.company_id,
        "association_id": books.association_id,
        "period_id": books.periods[period].id,
        "version": version,
        "note": None,
        "content_version": 1,
        "content": "{}",
        "made_by_type": "system",
        "made_by_id": None,
        **columns,
    }
    names = ", ".join(row)
    marks = ", ".join("%s::jsonb" if name == "content" else "%s" for name in row)
    ((row_id,),) = run_sql(
        f"INSERT INTO board_packet ({names}) VALUES ({marks}) RETURNING id",
        list(row.values()),
        using,
    )
    assert isinstance(row_id, UUID)
    return row_id
