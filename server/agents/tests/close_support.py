"""Test support for the close desk: one association whose January the tests
know to the cent, with a bank account behind each of its two cash accounts
and both statements of the month taken in; and what a test does with a
preparation's steps.

Not a test module. Everything is built through commands, as the fixtures
are.
"""

import datetime
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from actions.actor import Actor
from actions.execute import CommandOutcome
from actions.models import Proposal
from actions.tests.world import World
from agents.close import Prepared, prepare_month
from agents.close_sheet import Sheet, close_sheet
from agents.models import ClosePreparation
from conftest import executed, run_command
from ledger.models import BankLine, BankMatch, BankReconciliation, JournalEntry, Period
from ledger.tests.banking import (
    StatementLine,
    import_statement,
    open_payload,
    transfer,
)
from ledger.tests.books import Books, books_of, new_association, set_up_payload
from ledger.tests.documents import bill, payment_payload
from ledger.tests.payments import approve, new_bill, pay_bill

JANUARY = "2025-01"
# A day after January 2025 has ended, and the month's last day.
AFTER_JANUARY = datetime.date(2025, 2, 1)
LAST_OF_JANUARY = datetime.date(2025, 1, 31)

# January's two statements of the desk's books, as the bank lists them.
OPERATING_LINES: list[StatementLine] = [
    ("2025-01-11", "deposit", 30_000, "DEP-check-2025-01-10"),
    ("2025-01-15", "transfer", 10_000, "TRF-2025-01-15", "out"),
    ("2025-01-24", "check", 12_500, "1001"),
    ("2025-01-31", "fee", 1_500, "FEE-2025-01"),
]
RESERVE_LINES: list[StatementLine] = [
    ("2025-01-15", "transfer", 10_000, "TRF-2025-01-15", "in"),
    ("2025-01-31", "interest", 300, "INT-2025-01"),
]
# What the statements open and close with.
OPERATING_OPENING = 100_000
OPERATING_CLOSING = 106_000
RESERVE_OPENING = 50_000
RESERVE_CLOSING = 60_300
# The four figures each reconciliation stores once every step is carried
# out, worked out by hand: the statement's closing balance, the books'
# balance, the deposits in transit and the outstanding payments.
OPERATING_FIGURES = (106_000, 119_000, 20_000, 7_000)
RESERVE_FIGURES = (60_300, 60_300, 0, 0)
# The seven commands of the month's close, in their order.
SEVEN = [
    "match_bank_statement",
    "record_bank_item",
    "reconcile_bank_account",
    "match_bank_statement",
    "record_bank_item",
    "reconcile_bank_account",
    "close_period",
]


@dataclass(frozen=True)
class Desk:
    """One association of company A whose January 2025 is ready to be
    closed. The company must be set.

    It opens 2025 with 1,000.00 of operating cash and 500.00 of reserve
    cash, each behind a bank account. In January the books hold an
    assessment of 400.00, 100.00 of it the reserve fund's; owner payments
    of 300.00 on the 10th, by check, and 200.00 on the 31st, by bank
    transfer; a check of 125.00 issued on the 20th and one of 70.00 on the
    30th; and a transfer of 100.00 to the reserve account on the 15th.

    The operating statement shows the first deposit on the 11th, the
    transfer on the 15th, the first check on the 24th and a fee of 15.00 on
    the 31st, and closes at 1,060.00. The reserve statement shows the
    transfer on the 15th and interest of 3.00 on the 31st, and closes at
    603.00. So the second deposit is in transit and the second check
    outstanding, and once the fee and the interest are recorded both
    accounts agree with the bank.
    """

    world: World
    books: Books
    unit_id: UUID
    operating_account: UUID
    reserve_account: UUID
    operating_statement: UUID
    reserve_statement: UUID

    @property
    def association_id(self) -> UUID:
        return self.books.association_id

    @property
    def accountant(self) -> Actor:
        return self.world.actors["accountant"]

    def sheet(self, today: datetime.date = AFTER_JANUARY) -> Sheet:
        """The month's sheet as of a day, by default one after January."""
        return close_sheet(self.association_id, today)

    def prepare(self, **options: Any) -> Prepared:
        """Run the runner for this association alone, as of a day after
        January unless the test hands one over."""
        options.setdefault("today", AFTER_JANUARY)
        return prepare_month(self.world.company.id, self.association_id, **options)

    def line(self, statement_id: UUID, line_no: int) -> UUID:
        """The id of one line of a statement."""
        line_id: UUID = BankLine.objects.values_list("id", flat=True).get(
            statement_id=statement_id, line_no=line_no
        )
        return line_id

    def period(self, month: str = JANUARY) -> Period:
        return Period.objects.get(
            association_id=self.association_id, first_day=f"{month}-01"
        )


def build_desk(
    world: World,
    *,
    name: str | None = None,
    operating_extra: list[StatementLine] | None = None,
    reserve_extra: list[StatementLine] | None = None,
    statements: bool = True,
) -> Desk:
    """Build the desk's association through commands, as the admin, under a
    name of its own unless one is given. `operating_extra` and
    `reserve_extra` are lines put at the end of a statement: the bank's
    side then no longer agrees with the books, which a test of the places
    does not need. With `statements` false no statement is taken in."""
    admin = world.admin
    association_id = new_association(admin, name)
    executed(
        "set_up_ledger",
        set_up_payload(association_id, JANUARY, OPERATING_OPENING, RESERVE_OPENING),
        admin,
    )
    books = books_of(association_id)
    accounts = {
        role: UUID(
            executed(
                "open_bank_account",
                open_payload(books, role, opening, name=account_name),
                admin,
            )["bank_account_id"]
        )
        for role, opening, account_name in (
            ("operating_cash", OPERATING_OPENING, "Operating account"),
            ("reserve_cash", RESERVE_OPENING, "Reserve account"),
        )
    }
    unit_id = world.fresh_unit(association_id)
    bill(admin, unit_id, JANUARY, "2025-01-01", 40_000, 10_000)
    executed(
        "record_owner_payment",
        payment_payload(unit_id, "2025-01-10", 30_000, "check"),
        admin,
    )
    executed(
        "record_owner_payment",
        payment_payload(unit_id, "2025-01-31", 20_000, "ach"),
        admin,
    )
    for amount_cents, paid_date, number in (
        (12_500, "2025-01-20", 1001),
        (7_000, "2025-01-30", 1002),
    ):
        bill_id = new_bill(
            admin, books, world.company.vendor_id, amount_cents, "2025-01-05"
        )
        approve(world.actors["manager"], bill_id, "2025-01-06")
        pay_bill(admin, bill_id, paid_date, amount_cents, check_number=number)
    transfer(admin, books, "2025-01-15", 10_000)
    operating = reserve = UUID(int=0)
    if statements:
        operating = import_statement(
            admin,
            accounts["operating_cash"],
            JANUARY,
            OPERATING_OPENING,
            OPERATING_LINES + (operating_extra or []),
        )
        reserve = import_statement(
            admin,
            accounts["reserve_cash"],
            JANUARY,
            RESERVE_OPENING,
            RESERVE_LINES + (reserve_extra or []),
        )
    return Desk(
        world=world,
        books=books,
        unit_id=unit_id,
        operating_account=accounts["operating_cash"],
        reserve_account=accounts["reserve_cash"],
        operating_statement=operating,
        reserve_statement=reserve,
    )


# --- A preparation and its steps -----------------------------------------------


def preparations(association_id: UUID) -> list[ClosePreparation]:
    """An association's preparations, by month and then number."""
    return list(
        ClosePreparation.objects.filter(association_id=association_id).order_by(
            "period__first_day", "number"
        )
    )


def proposals_of(preparation: ClosePreparation) -> list[Proposal]:
    """The proposals of a preparation's steps, in the steps' order."""
    by_id = {
        str(proposal.id): proposal
        for proposal in Proposal.objects.filter(
            pk__in=[step["proposal_id"] for step in preparation.steps]
        )
    }
    return [by_id[step["proposal_id"]] for step in preparation.steps]


def approve_step(actor: Actor, proposal_id: UUID | str) -> CommandOutcome:
    """Run approve_proposal for one step and return how it ended."""
    return run_command("approve_proposal", {"proposal_id": str(proposal_id)}, actor)


def approve_steps(actor: Actor, preparation: ClosePreparation, count: int) -> None:
    """Approve the first `count` pending steps of a preparation, in order.
    Each must be carried out."""
    pending = [
        proposal
        for proposal in proposals_of(preparation)
        if proposal.status == "pending"
    ]
    for proposal in pending[:count]:
        outcome = approve_step(actor, proposal.id)
        assert outcome.outcome == "executed", (proposal.command_name, outcome)


def reject_pending(
    actor: Actor, preparation: ClosePreparation, reason: str | None = None
) -> int:
    """Reject every pending step of a preparation, the last first, as the
    page does. Returns how many were rejected."""
    pending = [
        proposal
        for proposal in proposals_of(preparation)
        if proposal.status == "pending"
    ]
    for proposal in reversed(pending):
        payload: dict[str, Any] = {"proposal_id": str(proposal.id)}
        if reason is not None:
            payload["reason"] = reason
        executed("reject_proposal", payload, actor)
    return len(pending)


def carried_out(association_id: UUID) -> dict[str, Any]:
    """What the steps of a close leave in the books of an association: the
    matches, the bank's items, the reconciliations and the months that are
    closed. All empty while nothing was carried out."""
    return {
        "matches": BankMatch.objects.filter(association_id=association_id).count(),
        "bank_items": JournalEntry.objects.filter(
            association_id=association_id, kind="bank_item"
        ).count(),
        "reconciliations": BankReconciliation.objects.filter(
            association_id=association_id
        ).count(),
        "closed": sorted(
            period.first_day.isoformat()[:7]
            for period in Period.objects.filter(
                association_id=association_id, status="closed"
            )
        ),
    }


NOTHING_CARRIED_OUT = {
    "matches": 0,
    "bank_items": 0,
    "reconciliations": 0,
    "closed": [],
}
