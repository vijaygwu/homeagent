"""Test support for the board report agent: one association with books the
tests write out by hand, a scripted model, and what a reply is built from.

Not a test module. Everything is built through commands, as the fixtures
are.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from actions.actor import Actor
from actions.models import Proposal
from actions.tests.world import World
from agents.files import AgentFiles
from agents.models import BoardReportDraft
from agents.report import MAKE_COMMAND
from agents.report_model import (
    BoardReportReply,
    ReportReply,
    ReportRequest,
    ReportStatement,
    stand_in_reply,
)
from agents.report_sheet import (
    Account,
    Bill,
    Figure,
    Item,
    Sheet,
    amount,
    cents_of,
    report_plan,
    report_sheet,
)
from agents.spend import Clock, SpendGuard
from agents.tests.support import HELD
from conftest import executed
from ledger.models import Period
from ledger.tests.books import Books, books_of, new_association, set_up_payload
from ledger.tests.closing import close
from ledger.tests.documents import bill, invoice_payload, pay
from ledger.tests.payments import approve, pay_bill
from packets.models import BoardPacket

Json = dict[str, Any]

# The office's three vendors, by the short name the tests use. One name
# holds a comma.
ROBINSON = "Robinson Group"
LEE = "Lee, Hall and Sons"
ZETA = "Zeta Roofing"


@dataclass
class Office:
    """Company A of two_companies with one more association, whose books
    the tests know to the cent. The company must be set.

    It opens 2025 with 5,000.00 of operating cash and 9,000.00 of reserve
    cash, and no bank account, so a month closes with no reconciliation.

    Two homes are billed 300.00 for January, 50.00 of it for the reserve
    fund, due 2025-01-01. The first pays 300.00 on January 10. The second
    pays nothing, and owes 300.00 at the month's end.

    Seven bills. Plumbing (6200): `P-1` of 2,500.00 dated January 5 and
    `P-2` of 2,500.00 dated January 3, both from Robinson Group, `P-3` of
    1,000.00 dated January 20 from Lee, Hall and Sons, and `P-4` of
    9,000.00 dated February 2 from Robinson Group. Landscaping (6100):
    `L-1` of 400.00 dated January 10 from Lee, Hall and Sons, paid on
    January 25. Roofing (7100), of the reserve fund: `R-1` of 3,000.00
    dated January 15 from Zeta Roofing, paid on February 5, and `R-0` of
    3,000.00 dated January 15 from Lee, Hall and Sons, paid on January 30.

    So in January the operating fund earns 500.00 and spends 6,400.00, a
    loss of 5,900.00; its cash at the month's end is 5,000.00 + 300.00 -
    400.00 = 4,900.00; the reserve fund earns 100.00, spends 6,000.00 and
    holds 9,000.00 - 3,000.00 = 6,000.00. Three vendors' bills wait at the
    month's end, 9,000.00 in all: `P-1`, `P-2`, `P-3` and `R-1`, of which
    the largest is `R-1`.

    With `budget`, a budget for 2025 is adopted: each month 500.00 of
    operating assessments, 1,000.00 of plumbing and 500.00 of landscaping,
    and 100.00 of reserve assessments. Roofing has no budget. So the
    budgeted result of January is 500.00 - 1,500.00 = -1,000.00, and the
    month is behind it by 4,900.00; plumbing is over by 5,000.00 and
    roofing by 6,000.00, each well over; landscaping is under.
    """

    world: World
    books: Books
    units: tuple[UUID, UUID]
    # By the vendor's name.
    vendors: dict[str, UUID]
    # By invoice number.
    bills: dict[str, UUID]

    @property
    def company_id(self) -> UUID:
        return self.world.company.id

    @property
    def association_id(self) -> UUID:
        return self.books.association_id

    @property
    def admin(self) -> Actor:
        return self.world.admin

    @property
    def system(self) -> Actor:
        return Actor.system(self.company_id)

    def period(self, month: str = "2025-01") -> Period:
        """A month of the office's ledger, read now."""
        return Period.objects.get(
            association_id=self.association_id, first_day=f"{month}-01"
        )

    def sheet(self, month: str = "2025-01") -> Sheet:
        return report_sheet(self.association_id, self.period(month))

    def plan(self, month: str = "2025-01") -> tuple[Item, ...]:
        return report_plan(self.sheet(month))

    def draft_of(self, month: str = "2025-01") -> BoardReportDraft | None:
        return BoardReportDraft.objects.filter(
            association_id=self.association_id, period=self.period(month)
        ).first()

    def proposals(self) -> list[Proposal]:
        """The proposals of `make_board_packet` for the office's
        association, oldest first."""
        return list(
            Proposal.objects.filter(
                association_id=self.association_id, command_name=MAKE_COMMAND
            ).order_by("created_at", "id")
        )

    def packets(self, month: str = "2025-01") -> list[BoardPacket]:
        return list(
            BoardPacket.objects.filter(
                association_id=self.association_id, period=self.period(month)
            ).order_by("version")
        )

    def make_packet(self, month: str = "2025-01", note: str | None = None) -> Json:
        """A packet of a closed month, made by the admin."""
        return executed(
            MAKE_COMMAND,
            {"association_id": str(self.association_id), "period": month, "note": note},
            self.admin,
        )

    def adopt_budget(self) -> None:
        executed(
            "adopt_budget",
            {
                "association_id": str(self.association_id),
                "first_month": "2025-01",
                "adopted_on": "2025-01-01",
                "lines": [
                    {
                        "account_id": self.books.account_id(role),
                        "monthly_cents": [cents] * 12,
                    }
                    for role, cents in (
                        ("operating_assessment_revenue", 50_000),
                        ("expense_plumbing", 100_000),
                        ("expense_landscaping", 50_000),
                        ("reserve_assessment_revenue", 10_000),
                    )
                ],
            },
            self.admin,
        )

    def set_level(self, level: str, *, company_wide: bool = False) -> None:
        """Set the level agents have for `make_board_packet`, for the
        office's association or for the whole company."""
        payload = {"command_name": MAKE_COMMAND, "level": level}
        if not company_wide:
            payload["association_id"] = str(self.association_id)
        executed("set_autonomy_level", payload, self.admin)


def new_vendor(world: World, name: str, trade: str) -> UUID:
    return UUID(
        executed("create_vendor", {"name": name, "trade": trade}, world.admin)[
            "vendor_id"
        ]
    )


def record_bill(
    world: World,
    books: Books,
    vendor_id: UUID,
    role: str,
    invoice_date: str,
    amount_cents: int,
    invoice_number: str,
    description: str = "Monthly service",
    paid_on: str | None = None,
) -> UUID:
    """Record a vendor invoice and, with a date, have the manager approve
    it on its own date and the admin pay it on that date."""
    bill_id = UUID(
        executed(
            "record_vendor_invoice",
            {
                **invoice_payload(
                    books, vendor_id, role, invoice_date, amount_cents, invoice_number
                ),
                "description": description,
            },
            world.admin,
        )["bill_id"]
    )
    if paid_on is not None:
        approve(world.actors["manager"], bill_id, invoice_date)
        pay_bill(world.admin, bill_id, paid_on, amount_cents)
    return bill_id


def build_office(
    world: World,
    *,
    budget: bool = True,
    close_january: bool = True,
    name: str | None = None,
) -> Office:
    """Build the office's association through commands, as the admin,
    under a name of its own unless one is given."""
    admin = world.admin
    association_id = new_association(admin, name)
    executed(
        "set_up_ledger",
        set_up_payload(association_id, "2025-01", 500_000, 900_000),
        admin,
    )
    books = books_of(association_id)
    units = (
        world.fresh_unit(books.association_id),
        world.fresh_unit(books.association_id),
    )
    for unit_id in units:
        bill(admin, unit_id, "2025-01", "2025-01-01", 30_000, 5_000)
    pay(admin, units[0], "2025-01-10", 30_000)
    number = world.number()
    # Made in an order that is not the order of their names, each under a
    # name no other test's vendor has.
    names = {
        ZETA: f"{ZETA} {number}",
        ROBINSON: f"{ROBINSON} {number}",
        LEE: f"{LEE} {number}",
    }
    vendors = {
        ZETA: new_vendor(world, names[ZETA], "roofing"),
        ROBINSON: new_vendor(world, names[ROBINSON], "plumbing"),
        LEE: new_vendor(world, names[LEE], "landscaping"),
    }
    bills = {}
    for invoice_number, vendor, role, date, cents, paid_on in (
        ("P-1", ROBINSON, "expense_plumbing", "2025-01-05", 250_000, None),
        ("P-2", ROBINSON, "expense_plumbing", "2025-01-03", 250_000, None),
        ("P-3", LEE, "expense_plumbing", "2025-01-20", 100_000, None),
        ("P-4", ROBINSON, "expense_plumbing", "2025-02-02", 900_000, None),
        ("L-1", LEE, "expense_landscaping", "2025-01-10", 40_000, "2025-01-25"),
        ("R-1", ZETA, "expense_roofing", "2025-01-15", 300_000, "2025-02-05"),
        ("R-0", LEE, "expense_roofing", "2025-01-15", 300_000, "2025-01-30"),
    ):
        bills[invoice_number] = record_bill(
            world,
            books,
            vendors[vendor],
            role,
            date,
            cents,
            invoice_number,
            description=f"Work under {invoice_number}",
            paid_on=paid_on,
        )
    office = Office(
        world=world,
        books=books,
        units=units,
        vendors={name: vendors[short] for short, name in names.items()},
        bills=bills,
    )
    if budget:
        office.adopt_budget()
    if close_january:
        close(admin, books.association_id, "2025-01")
    return office


def vendor_name(office: Office, short: str) -> str:
    """The full name of one of the office's vendors, which ends in a number
    of its own."""
    return next(name for name in office.vendors if name.startswith(short))


# --- A sheet written out by hand ------------------------------------------------------


def figure(name: str, value: str, text: str | None = None) -> Figure:
    return Figure(name, text or f"Text of {name}", value)


def hand_bill(
    account: str, invoice_number: str, amount: str, vendor: str = ROBINSON
) -> Bill:
    return Bill(
        account_code=account,
        account_name=f"Account {account}",
        vendor=vendor,
        invoice_number=invoice_number,
        invoice_date="2025-01-10",
        description=f"Work under {invoice_number}",
        amount=amount,
    )


def hand_sheet(
    *,
    accounts: dict[str, tuple[str, str | None]] | None = None,
    units_owing: int = 2,
    owed: str = "600.00",
    owners_over_90: str = "0.00",
    vendors_owed: int = 1,
    vendors_over_90: str = "0.00",
    budget: bool = True,
    bills: tuple[Bill, ...] = (),
    waiting: Bill | None = None,
    extra: tuple[Figure, ...] = (),
) -> Sheet:
    """A sheet written out by hand. `accounts` gives, by code, what each
    account spent in the year so far and its budget of the year so far, or
    None for no budget figure; the figure of how far over it is is worked
    out as the sheet's own builder does."""
    figures = [
        figure("cash.operating", "4,900.00"),
        figure("cash.reserve", "6,000.00"),
        figure("result_month.operating", "-5,900.00"),
        figure("result_ytd.operating", "-5,900.00"),
    ]
    if budget:
        figures += [
            figure("budget_result_ytd.operating", "-1,000.00"),
            figure("behind_ytd.operating", "4,900.00"),
        ]
    figures += [
        figure("owners.units_owing", str(units_owing)),
        figure("owners.owed", owed),
        figure("owners.over_90", owners_over_90),
        figure("vendors.vendors_owed", str(vendors_owed)),
        figure("vendors.owed", "9,000.00"),
        figure("vendors.over_90", vendors_over_90),
        *extra,
    ]
    of_accounts = accounts or {}
    figures += [
        figure(f"spent_ytd.{code}", spent) for code, (spent, _) in of_accounts.items()
    ]
    figures += [
        figure(f"budget_ytd.{code}", budgeted)
        for code, (_, budgeted) in of_accounts.items()
        if budgeted is not None
    ]
    for code, (spent, budgeted) in of_accounts.items():
        if budgeted is not None and cents_of(spent) > cents_of(budgeted):
            figures.append(
                figure(f"over_ytd.{code}", amount(cents_of(spent) - cents_of(budgeted)))
            )
    return Sheet(
        figures=tuple(figures),
        accounts=tuple(Account(code, f"Account {code}") for code in of_accounts),
        largest_bills=bills,
        largest_waiting=waiting,
    )


# --- A scripted model ----------------------------------------------------------------

Scripted = BoardReportReply | ReportReply | BaseException
Script = Callable[[ReportRequest], Scripted]


def statements(*texts: str) -> BoardReportReply:
    """A reply with one statement for each text, numbered from 1."""
    return BoardReportReply(
        statements=[
            ReportStatement(item=number, text=text)
            for number, text in enumerate(texts, start=1)
        ]
    )


def good(request: ReportRequest) -> BoardReportReply:
    """A reply that passes every check: the stand-in's own."""
    return stand_in_reply(request)


def no_draft(kind: Any) -> ReportReply:
    """A reply that holds no statements: refused, truncated, unparsed or
    too large."""
    return ReportReply(
        draft=None, no_draft=kind, model="scripted", prompt_version="v-test"
    )


class ScriptedReportModel:
    """A model that writes what a test tells it to, and keeps the requests
    it was given."""

    model_id = "scripted"

    def __init__(self, *answers: Scripted | Script) -> None:
        self._answers = list(answers)
        self.requests: list[ReportRequest] = []

    def write(self, request: ReportRequest) -> ReportReply:
        self.requests.append(request)
        if not self._answers:
            raise AssertionError("the model was called more often than scripted")
        # The last answer is given again for every further call.
        given = self._answers.pop(0) if len(self._answers) > 1 else self._answers[0]
        if callable(given):
            given = given(request)
        if isinstance(given, BaseException):
            raise given
        if isinstance(given, ReportReply):
            return given
        return ReportReply(
            draft=given,
            no_draft=None,
            model=self.model_id,
            prompt_version=request.prompt.version,
            input_tokens=11,
            output_tokens=7,
            cache_read_tokens=5,
            cache_write_tokens=3,
        )


def held_for_reports(
    files: AgentFiles, clock: Clock | None = None, **options: Any
) -> SpendGuard:
    """A guard as a command of this agent has it before it builds a model:
    over all three tracked records, the lock taken, and the ledger found
    readable or created. A guard that cannot be used lets go of its lock."""
    guard = SpendGuard(files.report_spend, clock=clock, **options)
    guard.lock()
    HELD.append(guard)
    try:
        guard.ready()
    except BaseException:
        guard.unlock()
        raise
    return guard
