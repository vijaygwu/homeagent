"""The month's sheet (BR-1), on books built by commands, and the plan of a
report (BR-2), on sheets written out by hand."""

from uuid import UUID

import pytest

from actions.tests.world import World, table_rows
from agents.report_sheet import (
    BILLS_WAITING,
    CASH,
    OVER_BUDGET,
    OWNERS,
    RESULT,
    Figure,
    Item,
    amount,
    cents_of,
    count_of,
    report_plan,
    report_sheet,
    well_over,
)
from agents.tests.report_support import (
    LEE,
    ROBINSON,
    ZETA,
    build_office,
    figure,
    hand_bill,
    hand_sheet,
    new_vendor,
    record_bill,
    vendor_name,
)
from conftest import executed
from ledger.models import Period
from ledger.tests.books import books_of
from ledger.tests.closing import close

# --- BR-1: the sheet -----------------------------------------------------------------

JANUARY_FIGURES = [
    ("cash.operating", "Cash of the Operating fund at the month's end", "4,900.00"),
    ("cash.reserve", "Cash of the Reserve fund at the month's end", "6,000.00"),
    ("result_month.operating", "Result of the month, operating fund", "-5,900.00"),
    ("result_ytd.operating", "Result of the year so far, operating fund", "-5,900.00"),
    (
        "budget_result_ytd.operating",
        "Budgeted result of the year so far, operating fund",
        "-1,000.00",
    ),
    ("behind_ytd.operating", "The year so far is behind its budget by", "4,900.00"),
    ("owners.units_owing", "Homes that owe", "1"),
    ("owners.owed", "Owed by owners", "300.00"),
    ("owners.over_90", "Owed by owners for more than 90 days", "0.00"),
    ("vendors.vendors_owed", "Vendors owed", "3"),
    ("vendors.owed", "Owed to vendors", "9,000.00"),
    ("vendors.over_90", "Owed to vendors for more than 90 days", "0.00"),
    ("spent_ytd.6100", "Landscaping, spent in the year so far", "400.00"),
    ("spent_ytd.6200", "Plumbing, spent in the year so far", "6,000.00"),
    ("spent_ytd.7100", "Roofing, spent in the year so far", "6,000.00"),
    ("budget_ytd.6100", "Landscaping, budget of the year so far", "500.00"),
    ("budget_ytd.6200", "Plumbing, budget of the year so far", "1,000.00"),
    ("budget_ytd.7100", "Roofing, budget of the year so far", "0.00"),
    ("over_ytd.6200", "Plumbing, over its budget of the year so far by", "5,000.00"),
    ("over_ytd.7100", "Roofing, over its budget of the year so far by", "6,000.00"),
]


def _as_rows(figures: tuple[Figure, ...]) -> list[tuple[str, str, str]]:
    return [(one.name, one.text, one.value) for one in figures]


@pytest.mark.django_db
def test_sheet_figures(world: World) -> None:
    """protects=every figure a report can rest on is what the books hold,
    under its name and its text, in the stated order;
    fails_when=a figure is off, missing, out of order, or a negative result
    is written without its sign;
    no_claim=hand-built books of one association with no bank account.
    """
    office = build_office(world)
    sheet = office.sheet()

    assert _as_rows(sheet.figures) == JANUARY_FIGURES
    assert [(account.code, account.name) for account in sheet.accounts] == [
        ("6100", "Landscaping"),
        ("6200", "Plumbing"),
        ("7100", "Roofing"),
    ]
    # The two counts are counts, and every other figure an amount.
    assert [one.name for one in sheet.figures if one.is_count] == [
        "owners.units_owing",
        "vendors.vendors_owed",
    ]
    for one in sheet.figures:
        if not one.is_count:
            assert amount(cents_of(one.value)) == one.value


def test_amounts_are_written_with_commas_two_decimals_and_a_sign() -> None:
    """An amount's value is dollars with two decimals and commas between
    thousands, a negative one with `-` before it, and reads back to the
    cent; a count's value is its digits."""
    for cents, text in (
        (123_456, "1,234.56"),
        (40, "0.40"),
        (-8_000, "-80.00"),
        (0, "0.00"),
        (100_000_000, "1,000,000.00"),
        (-5, "-0.05"),
    ):
        assert amount(cents) == text
        assert cents_of(text) == cents
    assert count_of("017") == 17
    for no_amount in ("1234.56", "1,234.5", "$1.00", "1,234", "", "12,34.00"):
        with pytest.raises(ValueError):
            cents_of(no_amount)
    with pytest.raises(ValueError):
        count_of("1,000")


@pytest.mark.django_db
def test_sheet_bills(world: World) -> None:
    """protects=a statement about an account rests on that account's two
    largest bills of the year so far, and the one about bills that wait on
    the largest that waits;
    fails_when=a smaller or a later bill is taken, equal amounts are in
    another order, a bill paid within the month waits, or one paid after
    it does not;
    no_claim=the tie on the vendor's name and on the bill's id is in the
    test below, on bills made for it.
    """
    office = build_office(world)
    sheet = office.sheet()
    robinson, lee, zeta = (
        vendor_name(office, short) for short in (ROBINSON, LEE, ZETA)
    )

    assert [
        (
            bill.account_code,
            bill.account_name,
            bill.vendor,
            bill.invoice_number,
            bill.invoice_date,
            bill.description,
            bill.amount,
        )
        for bill in sheet.largest_bills
    ] == [
        # One bill: the one.
        ("6100", "Landscaping", lee, "L-1", "2025-01-10", "Work under L-1", "400.00"),
        # Two of 2,500.00: the earlier date first. The third, of 1,000.00,
        # is left out, and so is P-4 of 9,000.00, dated after the month.
        (
            "6200",
            "Plumbing",
            robinson,
            "P-2",
            "2025-01-03",
            "Work under P-2",
            "2,500.00",
        ),
        (
            "6200",
            "Plumbing",
            robinson,
            "P-1",
            "2025-01-05",
            "Work under P-1",
            "2,500.00",
        ),
        # Two of 3,000.00 on one day: by the invoice number.
        ("7100", "Roofing", lee, "R-0", "2025-01-15", "Work under R-0", "3,000.00"),
        ("7100", "Roofing", zeta, "R-1", "2025-01-15", "Work under R-1", "3,000.00"),
    ]
    # R-0 was paid within the month and does not wait; R-1 was paid in
    # February and waits at the end of January; L-1 was paid in January.
    waiting = sheet.largest_waiting
    assert waiting is not None
    assert (waiting.invoice_number, waiting.vendor, waiting.amount) == (
        "R-1",
        zeta,
        "3,000.00",
    )

    # February, on top of January. The year so far holds both months, so
    # P-4 of February is plumbing's largest, and R-1, paid on February 5,
    # waits no longer.
    close(office.admin, office.association_id, "2025-02")
    february = office.sheet("2025-02")
    assert [
        bill.invoice_number
        for bill in february.largest_bills
        if bill.account_code == "6200"
    ] == ["P-4", "P-2"]
    figures = {one.name: one.value for one in february.figures}
    assert figures["spent_ytd.6200"] == "15,000.00"
    assert figures["budget_ytd.6200"] == "2,000.00"
    assert figures["result_month.operating"] == "-9,000.00"
    assert figures["result_ytd.operating"] == "-14,900.00"
    assert february.largest_waiting is not None
    assert february.largest_waiting.invoice_number == "P-4"
    assert figures["vendors.vendors_owed"] == "2"


@pytest.mark.django_db
def test_equal_bills_are_ordered_by_date_number_name_and_id(world: World) -> None:
    """Among equal amounts the earlier invoice date comes first, then the
    invoice number, then the vendor's name, then the bill's id; and an
    account with no bill has none on the sheet."""
    office = build_office(world, budget=False, close_january=False)
    number = world.number()
    first = new_vendor(world, f"Aaa Paving {number}", "paving")
    second = new_vendor(world, f"Bbb Paving {number}", "paving")
    # Two vendors, one invoice number, one day, one amount: by the name.
    for vendor_id in (second, first):
        record_bill(
            world,
            office.books,
            vendor_id,
            "expense_paving",
            "2025-01-08",
            70_000,
            "SAME",
        )
    close(office.admin, office.association_id, "2025-01")
    sheet = office.sheet()
    assert [
        (bill.vendor, bill.invoice_number)
        for bill in sheet.largest_bills
        if bill.account_code == "7300"
    ] == [(f"Aaa Paving {number}", "SAME"), (f"Bbb Paving {number}", "SAME")]
    # No bill was coded to painting: it has no bill on the sheet.
    assert not [bill for bill in sheet.largest_bills if bill.account_code == "7200"]


@pytest.mark.django_db
def test_sheet_without_a_budget(world: World) -> None:
    """With no budget the budget's figures, `ahead`, `behind` and every
    `over_ytd` are absent, and the rest is as it was."""
    office = build_office(world, budget=False)
    sheet = office.sheet()
    names = [one.name for one in sheet.figures]
    assert names == [
        name
        for name, _, _ in JANUARY_FIGURES
        if not name.startswith(("budget_", "behind_", "over_ytd."))
    ]
    assert not well_over(sheet)
    assert [item.kind for item in report_plan(sheet)] == [
        CASH,
        RESULT,
        OWNERS,
        BILLS_WAITING,
    ]

    # Once a budget is adopted, the month's sheet has them, and another
    # hash.
    before = sheet.figures_sha256
    office.adopt_budget()
    with_budget = office.sheet()
    assert _as_rows(with_budget.figures) == JANUARY_FIGURES
    assert with_budget.figures_sha256 != before


@pytest.mark.django_db
def test_the_year_so_far_starts_with_the_fiscal_year(world: World) -> None:
    """protects=what an account spent in the year so far, and its largest
    bills of the year so far, are counted from the fiscal year's first
    month;
    fails_when=a month before the fiscal year is counted in, or the
    calendar year is taken for the fiscal year;
    no_claim=one association whose fiscal year starts in February.
    """
    admin = world.admin
    association_id = UUID(
        executed(
            "create_association",
            {
                "name": f"February Year {world.number()}",
                "kind": "hoa",
                "state": "TX",
                "fiscal_year_start_month": 2,
            },
            admin,
        )["association_id"]
    )
    executed(
        "set_up_ledger",
        {
            "association_id": str(association_id),
            "first_period": "2025-01",
            "opening_operating_cash_cents": 1_000_000,
            "opening_reserve_cash_cents": 0,
        },
        admin,
    )
    books = books_of(association_id)
    vendor_id = new_vendor(world, f"Year Plumbing {world.number()}", "plumbing")
    record_bill(
        world, books, vendor_id, "expense_plumbing", "2025-01-20", 500_000, "JAN"
    )
    record_bill(
        world, books, vendor_id, "expense_plumbing", "2025-02-10", 70_000, "FEB"
    )
    # A budget for the year that starts in February: 100.00 a month of
    # plumbing, so that February is ahead of it by 30.00... and behind by
    # nothing: 700.00 was spent where 100.00 was planned.
    executed(
        "adopt_budget",
        {
            "association_id": str(association_id),
            "first_month": "2025-02",
            "adopted_on": "2025-02-01",
            "lines": [
                {
                    "account_id": books.account_id("expense_plumbing"),
                    "monthly_cents": [100_000] * 12,
                }
            ],
        },
        admin,
    )
    close(admin, association_id, "2025-01")
    executed(
        "close_fiscal_year",
        {"association_id": str(association_id), "fiscal_year": "2024-02"},
        admin,
    )
    close(admin, association_id, "2025-02")
    february = Period.objects.get(association_id=association_id, first_day="2025-02-01")

    sheet = report_sheet(association_id, february)
    figures = {one.name: one.value for one in sheet.figures}
    # January's 5,000.00 is of the year before.
    assert figures["spent_ytd.6200"] == "700.00"
    assert figures["budget_ytd.6200"] == "1,000.00"
    assert "over_ytd.6200" not in figures
    assert figures["result_ytd.operating"] == "-700.00"
    assert figures["budget_result_ytd.operating"] == "-1,000.00"
    # Ahead of its budget: the year so far lost less than was planned.
    assert figures["ahead_ytd.operating"] == "300.00"
    assert "behind_ytd.operating" not in figures
    assert [bill.invoice_number for bill in sheet.largest_bills] == ["FEB"]
    # The largest bill that waits is not held to the year: January's waits.
    assert sheet.largest_waiting is not None
    assert sheet.largest_waiting.invoice_number == "JAN"


@pytest.mark.django_db
def test_the_hash_changes_with_the_sheet_and_not_otherwise(world: World) -> None:
    """protects=a draft made from one sheet can be told from the month's
    sheet as it stands later;
    fails_when=the hash stays when a figure or a bill of the sheet changes,
    or moves when nothing of the sheet does;
    no_claim=the three changes tried here: a vendor's name, a bill dated
    after the month, a home added.
    """
    office = build_office(world)
    first = office.sheet()
    assert len(first.figures_sha256) == 64
    assert office.sheet().figures_sha256 == first.figures_sha256

    # Nothing of January's sheet: a bill dated in February, and a new home.
    record_bill(
        world,
        office.books,
        office.vendors[vendor_name(office, LEE)],
        "expense_plumbing",
        "2025-02-20",
        990_000,
        "P-9",
    )
    world.fresh_unit(office.association_id)
    assert office.sheet() == first
    assert office.sheet().figures_sha256 == first.figures_sha256

    # A bill of the sheet: the vendor of R-1 and of nothing else is renamed.
    executed(
        "update_vendor",
        {
            "vendor_id": str(office.vendors[vendor_name(office, ZETA)]),
            "name": "Omega Roofs",
        },
        office.admin,
    )
    renamed = office.sheet()
    assert renamed.figures == first.figures
    assert renamed.largest_waiting is not None
    assert renamed.largest_waiting.vendor == "Omega Roofs"
    assert renamed.figures_sha256 != first.figures_sha256


@pytest.mark.django_db
def test_reading_the_sheet_changes_no_row(world: World) -> None:
    """The sheet and the plan read; they write nothing."""
    office = build_office(world)
    before = table_rows()
    report_plan(office.sheet())
    assert table_rows() == before


# --- BR-2: the plan ------------------------------------------------------------------


def _kinds(items: tuple[Item, ...]) -> list[str]:
    return [item.kind for item in items]


def _names(item: Item) -> list[str]:
    return [one.name for one in item.figures]


def _over(items: tuple[Item, ...]) -> list[str]:
    return [
        "" if item.account is None else item.account.code
        for item in items
        if item.kind == OVER_BUDGET
    ]


def test_plan_rows() -> None:
    """protects=a report has the items the rules give, in order, each with
    its figures and its bills and no others;
    fails_when=an item is missing, out of order, or rests on another
    figure or bill than the table says;
    no_claim=a sheet written out in the test.
    """
    plumbing = (
        hand_bill("6200", "P-2", "2,500.00"),
        hand_bill("6200", "P-1", "2,500.00"),
    )
    other = hand_bill("6100", "L-1", "400.00", vendor=LEE)
    waiting = hand_bill("7100", "R-1", "3,000.00", vendor=ZETA)
    sheet = hand_sheet(
        accounts={
            "6100": ("400.00", "500.00"),
            "6200": ("6,000.00", "1,000.00"),
            "7100": ("6,000.00", "0.00"),
        },
        units_owing=2,
        owners_over_90="120.00",
        vendors_owed=3,
        vendors_over_90="75.00",
        bills=(other, *plumbing),
        waiting=waiting,
    )
    items = report_plan(sheet)

    assert _kinds(items) == [
        CASH,
        RESULT,
        OVER_BUDGET,
        OVER_BUDGET,
        OWNERS,
        BILLS_WAITING,
    ]
    cash, result, roofing, pipes, owners, bills_waiting = items
    assert _names(cash) == ["cash.operating", "cash.reserve"]
    assert _names(result) == [
        "result_month.operating",
        "result_ytd.operating",
        "budget_result_ytd.operating",
        "behind_ytd.operating",
    ]
    # Largest first: roofing is over by 6,000.00 and plumbing by 5,000.00.
    assert roofing.account is not None and pipes.account is not None
    assert (roofing.account.code, roofing.account.name) == ("7100", "Account 7100")
    assert _names(roofing) == ["spent_ytd.7100", "budget_ytd.7100", "over_ytd.7100"]
    # An account with no bill on the sheet has none.
    assert roofing.bills == ()
    assert _names(pipes) == ["spent_ytd.6200", "budget_ytd.6200", "over_ytd.6200"]
    # Its own bills, as the sheet has them, and not another account's.
    assert pipes.bills == plumbing
    assert _names(owners) == ["owners.units_owing", "owners.owed", "owners.over_90"]
    assert _names(bills_waiting) == [
        "vendors.vendors_owed",
        "vendors.owed",
        "vendors.over_90",
    ]
    assert bills_waiting.bills == (waiting,)
    # Only an over_budget item carries an account.
    assert [item.account is None for item in items] == [
        True,
        True,
        False,
        False,
        True,
        True,
    ]

    # An item's amounts: its figures that are amounts, without their sign,
    # and its bills' amounts. A count is not one.
    assert result.amounts == (590_000, 590_000, 100_000, 490_000)
    assert pipes.amounts == (600_000, 100_000, 500_000, 250_000, 250_000)
    assert owners.amounts == (60_000, 12_000)
    assert bills_waiting.amounts == (900_000, 7_500, 300_000)


def test_well_over_at_its_edges() -> None:
    """protects=an account is reported only when it is well over its
    budget: by at least 1,000.00 and by at least half of the budget;
    fails_when=an account over by 999.99 is reported, one over by 1,000.00
    and exactly half is not, or one over by less than half is;
    no_claim=sheets written out in the test.
    """

    def over(spent: str, budgeted: str) -> list[str]:
        return _over(report_plan(hand_sheet(accounts={"6200": (spent, budgeted)})))

    # Over by 999.99: not well over, whatever the budget.
    assert over("999.99", "0.00") == []
    assert over("1,099.99", "100.00") == []
    # Over by 1,000.00 and by exactly half of the budget of 2,000.00.
    assert over("3,000.00", "2,000.00") == ["6200"]
    # Over by 1,000.00 and by less than half of a budget of 2,000.01.
    assert over("3,000.01", "2,000.01") == []
    # A budget of zero and spending of 1,000.00.
    assert over("1,000.00", "0.00") == ["6200"]
    # Under its budget, and exactly on it.
    assert over("500.00", "9,000.00") == []
    assert over("9,000.00", "9,000.00") == []


def test_three_accounts_at_most_the_largest_first() -> None:
    """With four well over, the three with the largest overrun, a tie to
    the lower account code; largest first."""
    sheet = hand_sheet(
        accounts={
            "6100": ("3,000.00", "1,000.00"),
            "6110": ("9,000.00", "1,000.00"),
            "6120": ("3,000.00", "1,000.00"),
            "6130": ("2,500.00", "1,000.00"),
        }
    )
    assert [account.code for _, account in well_over(sheet)] == [
        "6110",
        "6100",
        "6120",
        "6130",
    ]
    assert _over(report_plan(sheet)) == ["6110", "6100", "6120"]
    # The tie between 6100 and 6120 decides which is left out when a larger
    # one joins: the lower code stays.
    more = hand_sheet(
        accounts={
            "6100": ("3,000.00", "1,000.00"),
            "6110": ("9,000.00", "1,000.00"),
            "6120": ("3,000.00", "1,000.00"),
            "6130": ("8,000.00", "1,000.00"),
        }
    )
    assert _over(report_plan(more)) == ["6110", "6130", "6100"]


def test_owners_and_bills_waiting() -> None:
    """protects=a report says of the owners and of the bills that wait only
    what is so;
    fails_when=a figure of the owners is in the plan when no home owes, an
    over-90 figure of zero is, or bills wait when no vendor is owed;
    no_claim=sheets written out in the test.
    """
    # No home owes: the item is there, with no figure.
    nobody = report_plan(hand_sheet(units_owing=0, owed="0.00"))
    owners = next(item for item in nobody if item.kind == OWNERS)
    assert owners.figures == () and owners.amounts == ()
    # Homes owe, nothing for more than 90 days.
    some = report_plan(hand_sheet(units_owing=3))
    assert _names(next(item for item in some if item.kind == OWNERS)) == [
        "owners.units_owing",
        "owners.owed",
    ]
    assert _names(next(item for item in some if item.kind == BILLS_WAITING)) == [
        "vendors.vendors_owed",
        "vendors.owed",
    ]
    # No vendor is owed: no item about bills that wait, and it is the last
    # when there is one.
    none_owed = report_plan(hand_sheet(vendors_owed=0))
    assert _kinds(none_owed) == [CASH, RESULT, OWNERS]
    assert _kinds(some)[-1] == BILLS_WAITING
    # Bills wait and the sheet names none as the largest: no bill.
    assert next(item for item in some if item.kind == BILLS_WAITING).bills == ()


def test_no_over_budget_without_a_budget() -> None:
    """With no budget there is no over_budget item, however much was
    spent, and the result has two figures."""
    sheet = hand_sheet(accounts={"6200": ("90,000.00", None)}, budget=False)
    items = report_plan(sheet)
    assert _over(items) == []
    assert _names(items[1]) == ["result_month.operating", "result_ytd.operating"]
    # The year so far exactly on its budget: no ahead and no behind.
    even = hand_sheet(
        budget=False, extra=(figure("budget_result_ytd.operating", "5.00"),)
    )
    assert _names(report_plan(even)[1]) == [
        "result_month.operating",
        "result_ytd.operating",
        "budget_result_ytd.operating",
    ]
