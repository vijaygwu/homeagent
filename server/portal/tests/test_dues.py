"""Where the assessments go, as an owner reads it (M3-4, acceptance criteria
1 to 9 of docs/specs/m3-4-where-the-assessments-go.md): who may read an
association's budgets, a year's budget line by line beside the year
before's, what the books hold through the year's latest closed month, which
year is in view, what was billed to the reader's own homes from their own
first day, the orders of the answer, and how many statements the reading
sends.

"Today" is the database's date, read once in a test with `read_today`. No
test sets a clock: where a rule is held at the day itself, the reading's
own function is handed a day of the test's choosing, as the endpoint hands
it the database's date.
"""

import itertools
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import World, table_rows
from conftest import PASSWORD, ApiClient, TwoCompanies, executed
from ledger.chart import ACCOUNTS
from ledger.tests.books import (
    Books,
    books_of,
    new_association,
    new_books,
    set_up_payload,
)
from ledger.tests.budgeting import adopt, equal_months
from ledger.tests.closing import close
from ledger.tests.documents import bill, day, invoice, new_vendor
from ledger.tests.reporting import general_entry, july_books, statement
from portal import api as portal_api
from portal import dues
from portal.tests.dues_support import (
    FIGURES,
    LISTS,
    NO_BUDGET,
    NO_STORE,
    TOO_LARGE,
    Four,
    Json,
    Reader,
    adopt_on,
    ask,
    home,
    lines_by_code,
    months,
    read,
    reader_of,
    totals,
)
from portal.tests.support import (
    LONG_AGO,
    NOT_FOUND,
    UNAUTHORIZED,
    new_email,
    new_owner,
    new_person,
    read_today,
    set_owners,
    signed_in,
    signed_up,
)
from tenancy.context import set_company
from tenancy.models import Association, Unit

# The words a statement that changes a row begins with.
CHANGING = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
# What is sent as `first_month` and is no month, written YYYY-MM, of the
# years 2000 to 2099.
NO_MONTHS = (
    "2025-13",
    "2025-00",
    "2025",
    "2025-1",
    "25-01",
    "1999-12",
    "2100-01",
    "2025-01-01",
    "January 2025",
)
# What marks the five statements every request of an owner's session sends
# around the endpoint's own: the request's savepoint and its release, the
# session, the fence and the login.
AROUND = (
    "SAVEPOINT",
    '"django_session"',
    "set_config('app.company_id'",
    '"portal_user"',
)
# How many statements the reading sends of its own, whatever the accounts,
# the charges and the homes. While no month of the year in view is closed,
# eight: two for the homes the person owns today, one for those of this
# association, one for the database's date, one for the years, one for the
# latest closed month, one for every line of both budgets and one for the
# charges of every home. With a closed month, the income statement's one
# more.
OWN_NO_MONTH_CLOSED = 8
OWN_WITH_A_MONTH_CLOSED = 9
# And with the five around them, as a request sends them.
STATEMENTS_NO_MONTH_CLOSED = 13
STATEMENTS_WITH_A_MONTH_CLOSED = 14


def _line(
    code: str,
    name: str,
    budget: int = 0,
    previous: int | None = 0,
    change: int | None = 0,
    so_far: int | None = 0,
) -> Json:
    """One line of the answer as the test writes it out: zeros unless
    given."""
    return {"code": code, "name": name, **_figures(budget, previous, change, so_far)}


def _figures(
    budget: int, previous: int | None, change: int | None, so_far: int | None
) -> Json:
    return {
        "budget_cents": budget,
        "previous_budget_cents": previous,
        "change_cents": change,
        "so_far_cents": so_far,
    }


def _alone(budget: int = 0) -> Four:
    """The four figures of a line of a year with no year before it and no
    closed month."""
    return (budget, None, None, None)


def _name(association_id: UUID) -> str:
    """An association's name as stored. The company must be set."""
    name: str = Association.objects.values_list("name", flat=True).get(
        pk=association_id
    )
    return name


def _label(unit_id: UUID) -> str:
    """A home's label as stored. The company must be set."""
    label: str = Unit.objects.values_list("label", flat=True).get(pk=unit_id)
    return label


def _charges(amount_cents: int, reserve_cents: int, count: int) -> Json:
    return {
        "amount_cents": amount_cents,
        "reserve_cents": reserve_cents,
        "count": count,
    }


# --- Books of two budgets and three closed months ---------------------------------

# The lines of the two budgets of `_two_years`, by account role, each with
# its sum over the twelve months beside it. `months(first, step)` is twelve
# unequal amounts that come to 12 x first + 66 x step.
BUDGET_2025 = {
    "operating_assessment_revenue": months(100_000, 1_000),  # 1,266,000
    "expense_landscaping": months(40_000, 700),  # 526,200
    "expense_pool": months(9_000, 10),  # 108,660
    "expense_plumbing": months(5_000, 3),  # 60,198, and no line in 2024
    "expense_bank_fees": months(150, 1),  # 1,866
    "reserve_assessment_revenue": months(20_000, 100),  # 246,600
    "reserve_interest_income": months(250, 1),  # 3,066
    "expense_roofing": months(5_000, 10),  # 60,660
    "expense_paving": months(700, 2),  # 8,532, and no line in 2024
}
BUDGET_2024 = {
    "operating_assessment_revenue": months(95_000, 500),  # 1,173,000
    "expense_landscaping": months(45_000, 100),  # 546,600
    # Other months than 2025's, and the same sum.
    "expense_pool": equal_months(9_055),  # 108,660
    "expense_electrical": months(1_200, 7),  # 14,862, and no line in 2025
    "expense_bank_fees": equal_months(150),  # 1,800
    "reserve_assessment_revenue": months(18_000, 50),  # 219,300
    "reserve_interest_income": equal_months(300),  # 3,600
    "expense_roofing": equal_months(5_055),  # 60,660
    "expense_painting": months(2_000, 1),  # 24,066, and no line in 2025
}


@dataclass(frozen=True)
class TwoYears:
    """Books whose reading the tests write out by hand: see `_two_years`."""

    books: Books
    unit_id: UUID
    # The owner of the one home, signed in.
    reader: Reader


def _two_years(world: World) -> TwoYears:
    """A new association with 100,000 cents of operating cash and 200,000
    of reserve cash on January 1, 2025, one home, owned since LONG_AGO by a
    person with a login, and two budgets: of 2025, adopted on 2024-11-18
    and adopted first, and of 2024, adopted on 2023-12-04. The ledger
    begins in January 2025, so 2024 has a budget and no month.

    January. The home is billed 30,000 on the 1st, 6,000 of it for the
    reserve fund. A landscaping invoice of 4,000 is dated the 20th. A
    general entry of the 22nd spends 900 of operating cash on the pool.

    February. The home is billed the same on the 1st. On the 5th the pool
    entry of January is reversed. A roofing invoice of 2,500, which the
    reserve fund bears, is dated the 10th. A general entry of the 12th
    spends 1,500 on the pool. A plumbing invoice of 1,200 is dated the 15th.

    March. The home is billed 31,000 on the 1st, 6,500 of it for the reserve
    fund. A general entry of the 3rd takes 300 of interest back out of the
    reserve cash, so that interest income has a debit and no credit. A
    landscaping invoice of 3,300 is dated the 10th. General entries of the
    12th and the 15th spend 45 of operating cash on bank fees and 800 of
    reserve cash on paving.

    April, which stays open. The home is billed 31,000 on the 1st, 6,500 of
    it for the reserve fund. A landscaping invoice of 9,999 is dated the
    2nd, a general entry of the 3rd spends 777 of reserve cash on painting,
    and one of the 4th adds 1,234 of interest to the reserve cash.

    January, February and March are then closed.
    """
    admin = world.admin
    books = new_books(admin, operating=100_000, reserve=200_000)
    association_id = books.association_id
    unit_id = world.fresh_unit(association_id)
    landscaper_id = world.company.vendor_id
    roofer_id = new_vendor(admin, "roofing")
    # The later year first, so that the years do not stand in the order
    # their budgets were adopted in.
    adopt_on(admin, books, "2025-01", "2024-11-18", **BUDGET_2025)
    adopt_on(admin, books, "2024-01", "2023-12-04", **BUDGET_2024)

    bill(admin, unit_id, "2025-01", "2025-01-01", 30_000, 6_000)
    invoice(admin, books, landscaper_id, "expense_landscaping", "2025-01-20", 4_000)
    pool = general_entry(
        admin, books, "2025-01-22", "expense_pool", "operating_cash", 900
    )

    bill(admin, unit_id, "2025-02", "2025-02-01", 30_000, 6_000)
    executed(
        "reverse_journal_entry",
        {"entry_id": pool, "entry_date": "2025-02-05", "memo": "Posted in error"},
        admin,
    )
    invoice(admin, books, roofer_id, "expense_roofing", "2025-02-10", 2_500)
    general_entry(admin, books, "2025-02-12", "expense_pool", "operating_cash", 1_500)
    invoice(admin, books, landscaper_id, "expense_plumbing", "2025-02-15", 1_200)

    bill(admin, unit_id, "2025-03", "2025-03-01", 31_000, 6_500)
    general_entry(
        admin, books, "2025-03-03", "reserve_interest_income", "reserve_cash", 300
    )
    invoice(admin, books, landscaper_id, "expense_landscaping", "2025-03-10", 3_300)
    general_entry(admin, books, "2025-03-12", "expense_bank_fees", "operating_cash", 45)
    general_entry(admin, books, "2025-03-15", "expense_paving", "reserve_cash", 800)

    bill(admin, unit_id, "2025-04", "2025-04-01", 31_000, 6_500)
    invoice(admin, books, landscaper_id, "expense_landscaping", "2025-04-02", 9_999)
    general_entry(admin, books, "2025-04-03", "expense_painting", "reserve_cash", 777)
    general_entry(
        admin, books, "2025-04-04", "reserve_cash", "reserve_interest_income", 1_234
    )

    for period in ("2025-01", "2025-02", "2025-03"):
        close(admin, association_id, period)
    reader = reader_of(world, {unit_id: LONG_AGO})
    return TwoYears(books, unit_id, reader)


# --- Criterion 3: two years, line by line -------------------------------------------


@pytest.mark.django_db
def test_an_owner_reads_two_years_line_by_line(world: World) -> None:
    """protects=criterion 3: an owner reads every line of the year's budget
    beside the year before's and the difference, what the books hold
    through the year's latest closed month, and totals that are the sums of
    their lines, with the years oldest first (criterion 8) and the accounts
    that have a line in one year alone or in neither (criterion 6);
    fails_when=a line's budget, year before, change or year so far is not
    the figure written out here from the lines adopted and the entries
    posted, a month of a budget is dropped or counted twice, the two years
    are swapped, the change is taken the other way round, the fourth month's
    entries are counted, `through` is not March 2025, a total is not the
    sum of its lines, or the answer holds a name it should not;
    no_claim=one association of hand-built books, two budgets, the standard
    chart; a year named and no year named give one answer here because both
    years have begun.
    """
    years = _two_years(world)
    association_id = years.books.association_id
    client = years.reader.client

    body = read(client, association_id, "2025-01")
    set_company(world.company.id)
    assert body == {
        "association": {"id": str(association_id), "name": _name(association_id)},
        # Oldest first, though the budget of 2025 was adopted first.
        "years": [
            {"first_month": "2024-01", "last_month": "2024-12"},
            {"first_month": "2025-01", "last_month": "2025-12"},
        ],
        "year": {
            "first_month": "2025-01",
            "last_month": "2025-12",
            "adopted_on": "2024-11-18",
            "previous": {"first_month": "2024-01"},
            # The third month: April holds entries and is open.
            "through": {
                "label": "2025-03",
                "first_day": "2025-03-01",
                "last_day": "2025-03-31",
            },
            "funds": [
                {
                    "code": "operating",
                    "name": "Operating fund",
                    "comes_in": [
                        # Rose. So far: 24,000 + 24,000 + 24,500, and not
                        # April's 24,500.
                        _line(
                            "4000", "Assessments", 1_266_000, 1_173_000, 93_000, 72_500
                        ),
                    ],
                    "pays_for": [
                        # Fell. So far: 4,000 + 3,300, and not April's 9,999.
                        _line("6100", "Landscaping", 526_200, 546_600, -20_400, 7_300),
                        # Stayed, on other months. So far: 900 - 900 + 1,500.
                        _line("6110", "Pool", 108_660, 108_660, 0, 1_500),
                        _line("6120", "Janitorial"),
                        _line("6130", "Pest control"),
                        # A line in 2025 alone: the change is all of it.
                        _line("6200", "Plumbing", 60_198, 0, 60_198, 1_200),
                        # A line in 2024 alone: the change is all of it,
                        # below zero.
                        _line("6210", "Electrical", 0, 14_862, -14_862, 0),
                        _line("6220", "Heating and cooling"),
                        _line("6230", "General repairs"),
                        _line("6240", "Tree service"),
                        _line("6300", "Bank fees", 1_866, 1_800, 66, 45),
                    ],
                    "comes_in_total": _figures(1_266_000, 1_173_000, 93_000, 72_500),
                    # 526,200 + 108,660 + 60,198 + 1,866; 546,600 + 108,660
                    # + 14,862 + 1,800; -20,400 + 60,198 - 14,862 + 66;
                    # 7,300 + 1,500 + 1,200 + 45.
                    "pays_for_total": _figures(696_924, 671_922, 25_002, 10_045),
                },
                {
                    "code": "reserve",
                    "name": "Reserve fund",
                    "comes_in": [
                        # So far: 6,000 + 6,000 + 6,500.
                        _line(
                            "4500",
                            "Reserve assessments",
                            246_600,
                            219_300,
                            27_300,
                            18_500,
                        ),
                        # A debit and no credit by March: below zero. April's
                        # 1,234 is not in it.
                        _line("4600", "Interest income", 3_066, 3_600, -534, -300),
                    ],
                    "pays_for": [
                        _line("7100", "Roofing", 60_660, 60_660, 0, 2_500),
                        # April's 777 is not in it.
                        _line("7200", "Painting", 0, 24_066, -24_066, 0),
                        _line("7300", "Paving", 8_532, 0, 8_532, 800),
                    ],
                    "comes_in_total": _figures(249_666, 222_900, 26_766, 18_200),
                    "pays_for_total": _figures(69_192, 84_726, -15_534, 3_300),
                },
            ],
        },
        "homes": [
            {
                "unit": {"id": str(years.unit_id), "label": _label(years.unit_id)},
                "owned_since": LONG_AGO,
                "charges": [_charges(30_000, 6_000, 2), _charges(31_000, 6_500, 2)],
            }
        ],
    }
    # Each total is the sum of its lines, figure by figure.
    for fund in body["year"]["funds"]:
        for name, total in LISTS:
            for figure in FIGURES:
                assert fund[total][figure] == sum(
                    line[figure] for line in fund[name]
                ), (fund["code"], name, figure)
    # Both years have begun, so with no year named the later is in view.
    assert read(client, association_id) == body


# --- Criterion 4: the budget is the income statement's ------------------------------


@pytest.mark.django_db
def test_the_budget_and_the_year_so_far_are_the_income_statements(
    world: World,
) -> None:
    """protects=criterion 4: every line's budget is the income statement's
    annual budget of a month of that year, account by account and fund by
    fund, the list of lines is the income statement's own, and every line's
    year so far is the statement's year to date of the month `through`
    names;
    fails_when=a fund or an account is missing, added, renamed or out of
    the statement's order, a budget differs from `annual_budget_cents` for
    January, March or December 2025, a year so far differs from
    `ytd_actual_cents` of March 2025, or a total differs from the
    statement's own;
    no_claim=the fixture of criterion 3 alone; the world's budget is held
    in test_world_balances.py; the year 2024 has no month and so no
    statement to hold its budget to.
    """
    years = _two_years(world)
    association_id = years.books.association_id
    body = read(years.reader.client, association_id, "2025-01")
    funds = body["year"]["funds"]
    assert body["year"]["through"]["label"] == "2025-03"

    set_company(world.company.id)
    compared = 0
    for period in ("2025-01", "2025-03", "2025-12"):
        income = statement("income statement", association_id, period)
        assert [(fund["code"], fund["name"]) for fund in funds] == [
            (fund["code"], fund["name"]) for fund in income["funds"]
        ]
        for fund, theirs in zip(funds, income["funds"], strict=True):
            for mine, accounts, total in (
                ("comes_in", "revenue_accounts", "revenue"),
                ("pays_for", "expense_accounts", "expenses"),
            ):
                assert [
                    (line["code"], line["name"], line["budget_cents"])
                    for line in fund[mine]
                ] == [
                    (account["code"], account["name"], account["annual_budget_cents"])
                    for account in theirs[accounts]
                ], (period, fund["code"], mine)
                assert (
                    fund[f"{mine}_total"]["budget_cents"]
                    == theirs[total]["annual_budget_cents"]
                ), (period, fund["code"], mine)
                compared += len(fund[mine])
    # Sixteen accounts, three months; nine of the sixteen have a line.
    assert compared == 3 * 16
    assert sum(1 for line in lines_by_code(body).values() if line[0] != 0) == 9

    # The year so far is the statement's own, of the month `through` names.
    march = statement("income statement", association_id, "2025-03")
    for fund, theirs in zip(funds, march["funds"], strict=True):
        for mine, accounts, total in (
            ("comes_in", "revenue_accounts", "revenue"),
            ("pays_for", "expense_accounts", "expenses"),
        ):
            assert [(line["code"], line["so_far_cents"]) for line in fund[mine]] == [
                (account["code"], account["ytd_actual_cents"])
                for account in theirs[accounts]
            ], (fund["code"], mine)
            assert (
                fund[f"{mine}_total"]["so_far_cents"]
                == theirs[total]["ytd_actual_cents"]
            ), (fund["code"], mine)
    # And not April's, which differs for five accounts.
    april = statement("income statement", association_id, "2025-04")
    so_far = {code: line[3] for code, line in lines_by_code(body).items()}
    later = {
        account["code"]: account["ytd_actual_cents"]
        for fund in april["funds"]
        for account in (*fund["revenue_accounts"], *fund["expense_accounts"])
    }
    assert {code for code in so_far if so_far[code] != later[code]} == {
        "4000",
        "4500",
        "4600",
        "6100",
        "7200",
    }


# --- Criterion 5: what is null, and what is in view ---------------------------------


@pytest.mark.django_db
def test_a_year_is_read_by_its_own_months_and_its_own_year_before(
    world: World,
) -> None:
    """protects=criterion 5, on the fixture of criterion 3: the earlier of
    two years, asked for by name, has no year before it and no closed month
    of its own, so `previous` and `through` are null and every year before,
    change and year so far is null, the totals' too, while its budget is
    its own lines';
    fails_when=`through` is a closed month of another year, a year so far
    is read from the books of 2025, `previous` is another year of the list,
    a budget figure is 2025's, or a null figure is sent as zero;
    no_claim=a year with a budget and no month in the ledger; the home's
    charges of 2024 are none since the ledger begins in 2025.
    """
    years = _two_years(world)
    association_id = years.books.association_id

    body = read(years.reader.client, association_id, "2024-01")
    year = body["year"]
    assert (year["first_month"], year["last_month"]) == ("2024-01", "2024-12")
    assert year["adopted_on"] == "2023-12-04"
    assert year["previous"] is None
    # Three months of 2025 are closed, and none of 2024.
    assert year["through"] is None
    assert lines_by_code(body) == {
        "4000": _alone(1_173_000),
        "6100": _alone(546_600),
        "6110": _alone(108_660),
        "6120": _alone(),
        "6130": _alone(),
        "6200": _alone(),
        "6210": _alone(14_862),
        "6220": _alone(),
        "6230": _alone(),
        "6240": _alone(),
        "6300": _alone(1_800),
        "4500": _alone(219_300),
        "4600": _alone(3_600),
        "7100": _alone(60_660),
        "7200": _alone(24_066),
        "7300": _alone(),
    }
    assert totals(body) == {
        ("operating", "comes_in"): _alone(1_173_000),
        # 546,600 + 108,660 + 14,862 + 1,800.
        ("operating", "pays_for"): _alone(671_922),
        ("reserve", "comes_in"): _alone(222_900),
        ("reserve", "pays_for"): _alone(84_726),
    }
    assert body["years"] == [
        {"first_month": "2024-01", "last_month": "2024-12"},
        {"first_month": "2025-01", "last_month": "2025-12"},
    ]
    # The home was owned through 2024 and billed nothing that year.
    (listed,) = body["homes"]
    assert (listed["unit"]["id"], listed["owned_since"], listed["charges"]) == (
        str(years.unit_id),
        LONG_AGO,
        [],
    )


@pytest.mark.django_db
def test_one_budget_and_no_closed_month_leave_the_figures_null(world: World) -> None:
    """protects=criterion 5: with one budget `previous` is null and every
    year before and change is null, the totals' too; with no closed month
    of the year `through` is null and every year so far is null, the
    totals' too, even though entries are posted; and once the month is
    closed the year so far stands while the year before stays null;
    fails_when=a figure of a year with no year before, or of a year with
    no closed month, is sent as a number, an open month's entries are sent
    as the year so far, or closing a month changes a year before or a
    budget;
    no_claim=one association, one budget of two accounts, one month.
    """
    admin = world.admin
    books = new_books(admin)
    association_id = books.association_id
    unit_id = world.fresh_unit(association_id)
    # Assessments of 1,266,000 and landscaping of 526,200 over the year.
    adopt(admin, books, "2025-01")
    bill(admin, unit_id, "2025-01", "2025-01-01", 30_000, 6_000)
    invoice(
        admin,
        books,
        world.company.vendor_id,
        "expense_landscaping",
        "2025-01-20",
        4_000,
    )
    reader = reader_of(world, {unit_id: LONG_AGO})

    body = read(reader.client, association_id)
    year = body["year"]
    assert body["years"] == [{"first_month": "2025-01", "last_month": "2025-12"}]
    assert (year["first_month"], year["adopted_on"]) == ("2025-01", "2025-01-01")
    assert year["previous"] is None
    assert year["through"] is None
    lines = lines_by_code(body)
    assert len(lines) == 16
    assert lines["4000"] == _alone(1_266_000)
    assert lines["6100"] == _alone(526_200)
    assert {
        code: line for code, line in lines.items() if code not in ("4000", "6100")
    } == dict.fromkeys(set(lines) - {"4000", "6100"}, _alone())
    assert totals(body) == {
        ("operating", "comes_in"): _alone(1_266_000),
        ("operating", "pays_for"): _alone(526_200),
        ("reserve", "comes_in"): _alone(),
        ("reserve", "pays_for"): _alone(),
    }

    # With January closed the books' figures stand, and there is still no
    # year before.
    close(admin, association_id, "2025-01")
    body = read(reader.client, association_id)
    year = body["year"]
    assert year["previous"] is None
    assert year["through"] == {
        "label": "2025-01",
        "first_day": "2025-01-01",
        "last_day": "2025-01-31",
    }
    lines = lines_by_code(body)
    assert lines["4000"] == (1_266_000, None, None, 24_000)
    assert lines["6100"] == (526_200, None, None, 4_000)
    assert lines["4500"] == (0, None, None, 6_000)
    assert {
        code: line
        for code, line in lines.items()
        if code not in ("4000", "4500", "6100")
    } == dict.fromkeys(set(lines) - {"4000", "4500", "6100"}, (0, None, None, 0))
    assert totals(body) == {
        ("operating", "comes_in"): (1_266_000, None, None, 24_000),
        ("operating", "pays_for"): (526_200, None, None, 4_000),
        ("reserve", "comes_in"): (0, None, None, 6_000),
        ("reserve", "pays_for"): (0, None, None, 0),
    }


@pytest.mark.django_db
def test_no_budget_and_no_ledger_read_as_no_year(world: World) -> None:
    """protects=criterion 5: an owner of a home of an association with a
    ledger and no budget, and of one with no ledger, reads its name, no
    year and no home;
    fails_when=either is refused, `years` or `homes` holds something,
    `year` is not null, or the association's name is missing;
    no_claim=two associations; a year asked for by name is then the 404 of
    a year with no budget, which is the reading as built.
    """
    admin = world.admin
    with_ledger = new_books(admin).association_id
    no_ledger = new_association(admin)
    billed = world.fresh_unit(with_ledger)
    # Billed, so that a home with charges is still not listed.
    bill(admin, billed, "2025-01", "2025-01-01", 30_000, 6_000)
    reader = reader_of(world, {billed: LONG_AGO, world.fresh_unit(no_ledger): LONG_AGO})

    for association_id in (with_ledger, no_ledger):
        body = read(reader.client, association_id)
        set_company(world.company.id)
        assert body == {
            "association": {
                "id": str(association_id),
                "name": _name(association_id),
            },
            "years": [],
            "year": None,
            "homes": [],
        }
        assert body["association"]["name"]
        # A year asked for by name is a year with no budget.
        missing = ask(reader.client, association_id, "2025-01")
        assert (missing.status_code, missing.json()) == (404, NO_BUDGET)


@pytest.mark.django_db
def test_the_year_in_view_is_the_latest_that_has_begun(world: World) -> None:
    """protects=criteria 5 and 7: with no year named the latest year whose
    first month has begun by the database's date is in view, the earlier of
    two where the later has not begun, the second of three where two have
    begun, and the earliest where none has begun; a year that has not begun
    is in view where it is asked for by name; and `years` stand oldest
    first whatever order the budgets were adopted in (criterion 8);
    fails_when=the latest year of all, or the earliest of all, is in view
    where another has begun, a year named is not the year in view, `years`
    stand in the order of adoption or newest first, or `previous` is not
    the year twelve months before;
    no_claim=fiscal years that start in January, worked out from the
    database's date: the year that holds today, the one before and the two
    after; none of them has a month in the ledger.
    """
    admin = world.admin
    this = read_today().date.year

    def named(year: int) -> str:
        return f"{year}-01"

    def budgeted(*years: int) -> UUID:
        """A new association with a budget of each of `years`, adopted in
        the order given: assessments of as many cents a month as the year's
        number, so that each budget is told from the others."""
        books = new_books(admin)
        for year in years:
            adopt(
                admin,
                books,
                named(year),
                operating_assessment_revenue=equal_months(year),
            )
        return books.association_id

    # Each adopted in another order than its years stand in.
    two = budgeted(this + 1, this)
    three = budgeted(this + 1, this - 1, this)
    ahead = budgeted(this + 2, this + 1)
    reader = reader_of(
        world,
        {
            world.fresh_unit(association_id): LONG_AGO
            for association_id in (two, three, ahead)
        },
    )

    def in_view(
        association_id: UUID, first_month: str | None = None
    ) -> tuple[list[tuple[str, str]], str, str | None, Four]:
        """The years listed, the year in view, the year before it and the
        figures of its assessments."""
        body = read(reader.client, association_id, first_month)
        year = body["year"]
        assert year["through"] is None
        return (
            [(entry["first_month"], entry["last_month"]) for entry in body["years"]],
            year["first_month"],
            None if year["previous"] is None else year["previous"]["first_month"],
            lines_by_code(body)["4000"],
        )

    def listed(*years: int) -> list[tuple[str, str]]:
        return [(named(year), f"{year}-12") for year in years]

    # Two budgets, the later of a year that has not begun: the earlier.
    assert in_view(two) == (
        listed(this, this + 1),
        named(this),
        None,
        _alone(12 * this),
    )
    # The later, where it is asked for by name.
    assert in_view(two, named(this + 1)) == (
        listed(this, this + 1),
        named(this + 1),
        named(this),
        (12 * (this + 1), 12 * this, 12, None),
    )
    assert in_view(two, named(this)) == in_view(two)

    # Three budgets, two of years that have begun: the second of the three,
    # neither the latest of all nor the earliest.
    assert in_view(three) == (
        listed(this - 1, this, this + 1),
        named(this),
        named(this - 1),
        (12 * this, 12 * (this - 1), 12, None),
    )
    assert in_view(three, named(this - 1))[1:] == (
        named(this - 1),
        None,
        _alone(12 * (this - 1)),
    )
    assert in_view(three, named(this + 1))[1:] == (
        named(this + 1),
        named(this),
        (12 * (this + 1), 12 * this, 12, None),
    )

    # Two budgets, both of years that have not begun: the earliest.
    assert in_view(ahead) == (
        listed(this + 1, this + 2),
        named(this + 1),
        None,
        _alone(12 * (this + 1)),
    )
    assert in_view(ahead, named(this + 2)) == (
        listed(this + 1, this + 2),
        named(this + 2),
        named(this + 1),
        (12 * (this + 2), 12 * (this + 1), 12, None),
    )


# --- Criterion 6: a line in one year alone --------------------------------------------


@pytest.mark.django_db
def test_an_account_budgeted_in_one_year_alone_changes_by_the_whole_amount(
    world: World,
) -> None:
    """protects=criterion 6: an account with a line in one of two years and
    none in the other is listed with zero for the year it has none, its
    change is the whole amount, above zero where the line is the year's
    and below zero where it is the year before's, and an account with a
    line in neither is listed with zeros;
    fails_when=such an account is left out, its missing year is null and
    not zero, its change is not the whole amount with its sign, or an
    account with no line is left out or holds a figure;
    no_claim=two budgets of one account each, in one fund; no month is
    closed.
    """
    admin = world.admin
    books = new_books(admin)
    association_id = books.association_id
    adopt(admin, books, "2024-01", expense_electrical=months(1_200, 7))  # 14,862
    adopt(admin, books, "2025-01", expense_plumbing=months(5_000, 3))  # 60,198
    reader = reader_of(world, {world.fresh_unit(association_id): LONG_AGO})

    body = read(reader.client, association_id, "2025-01")
    assert body["year"]["previous"] == {"first_month": "2024-01"}
    lines = lines_by_code(body)
    assert len(lines) == 16
    assert lines["6200"] == (60_198, 0, 60_198, None)
    assert lines["6210"] == (0, 14_862, -14_862, None)
    others = set(lines) - {"6200", "6210"}
    assert len(others) == 14
    assert {code: lines[code] for code in others} == dict.fromkeys(
        others, (0, 0, 0, None)
    )
    assert totals(body) == {
        ("operating", "comes_in"): (0, 0, 0, None),
        ("operating", "pays_for"): (60_198, 14_862, 45_336, None),
        ("reserve", "comes_in"): (0, 0, 0, None),
        ("reserve", "pays_for"): (0, 0, 0, None),
    }
    # Every account of the chart that earns or spends is listed, in the
    # chart's order within its fund.
    assert [
        line["code"]
        for fund in body["year"]["funds"]
        for name, _ in LISTS
        for line in fund[name]
    ] == [
        *("4000", "6100", "6110", "6120", "6130", "6200"),
        *("6210", "6220", "6230", "6240", "6300"),
        *("4500", "4600", "7100", "7200", "7300"),
    ]


# --- Criterion 7: a year with no budget, and a year that starts in July -------------


@pytest.mark.django_db
def test_a_year_with_no_budget_is_its_own_404(world: World) -> None:
    """protects=criterion 7: a `first_month` that names no budget of an
    association the reader owns a home in is 404 with "No budget of that
    year", for a year between two budgets, one before the first, one after
    the last, and a month of a budgeted year that is not its first; and
    `previous` is the year twelve months before or null, never the year
    before it in the list (criterion 5);
    fails_when=such a month is answered 200, another status or another
    body, a budgeted year is not found by its first month, or the year two
    years before is sent as `previous`;
    no_claim=budgets of 2023 and 2025 with none of 2024; fiscal years that
    start in January.
    """
    admin = world.admin
    books = new_books(admin)
    association_id = books.association_id
    # 1,266,000 for 2025, adopted first, and 1,080,660 for 2023.
    adopt(admin, books, "2025-01", operating_assessment_revenue=months(100_000, 1_000))
    adopt(admin, books, "2023-01", operating_assessment_revenue=months(90_000, 10))
    reader = reader_of(world, {world.fresh_unit(association_id): LONG_AGO})

    answers = set()
    for reason, first_month in (
        ("between two budgets", "2024-01"),
        ("before the first", "2022-01"),
        ("after the last", "2026-01"),
        ("the second month of a budgeted year", "2025-02"),
        ("the last month of a budgeted year", "2025-12"),
        ("the last month of the earlier year", "2023-12"),
        ("a month of the year between", "2024-07"),
    ):
        response = ask(reader.client, association_id, first_month)
        assert response.status_code == 404, reason
        assert response.json() == NO_BUDGET, reason
        assert NO_STORE in response.headers["Cache-Control"], reason
        answers.add(response.content)
    assert len(answers) == 1

    # Each budgeted year is found by its first month, and neither has a
    # year before it: 2024 has no budget.
    for asked, cents in (
        (None, 1_266_000),
        ("2025-01", 1_266_000),
        ("2023-01", 1_080_660),
    ):
        body = read(reader.client, association_id, asked)
        assert body["years"] == [
            {"first_month": "2023-01", "last_month": "2023-12"},
            {"first_month": "2025-01", "last_month": "2025-12"},
        ]
        assert body["year"]["first_month"] == (asked or "2025-01")
        assert body["year"]["previous"] is None
        assert lines_by_code(body)["4000"] == _alone(cents)
        assert totals(body)["operating", "comes_in"] == _alone(cents)


@pytest.mark.django_db
def test_a_fiscal_year_that_starts_in_july(world: World) -> None:
    """protects=criterion 7: an association whose fiscal year starts in
    July is read by that year: `years` and `year` name July and the June
    after it, `previous` is the July twelve months before, `through` is
    the latest closed month from July to June, the year so far is counted
    from July, and a charge due in June is of the earlier year and one due
    in July of the later;
    fails_when=a year is named by a January or runs to a December, a
    closed month of the year before, in the same calendar year, is sent as
    `through`, the year so far counts the months before July, or a charge
    is counted by the calendar year;
    no_claim=one association; books from January 2025 with the year from
    July 2024 closed and July and August 2025 closed; what the page calls
    such a year is the page's own test.
    """
    admin = world.admin
    books = july_books(admin)
    association_id = books.association_id
    unit_id = world.fresh_unit(association_id)
    vendor_id = world.company.vendor_id
    # The year from July 2024, whose months in the books are January to
    # June 2025: two assessments of 10,000, 2,000 of each for the reserve
    # fund, and 1,000 of landscaping.
    bill(admin, unit_id, "2025-05", "2025-05-01", 10_000, 2_000)
    bill(admin, unit_id, "2025-06", "2025-06-01", 10_000, 2_000)
    invoice(admin, books, vendor_id, "expense_landscaping", "2025-06-10", 1_000)
    # The year from July 2025: assessments of 11,000, 2,500 of each for the
    # reserve fund, 700 of plumbing in July and 300 of landscaping in
    # August. September stays open.
    bill(admin, unit_id, "2025-07", "2025-07-01", 11_000, 2_500)
    invoice(admin, books, vendor_id, "expense_plumbing", "2025-07-15", 700)
    bill(admin, unit_id, "2025-08", "2025-08-01", 11_000, 2_500)
    invoice(admin, books, vendor_id, "expense_landscaping", "2025-08-20", 300)
    bill(admin, unit_id, "2025-09", "2025-09-01", 11_000, 2_500)
    invoice(admin, books, vendor_id, "expense_landscaping", "2025-09-05", 5_555)
    # The later year's budget first.
    adopt(
        admin,
        books,
        "2025-07",
        operating_assessment_revenue=months(100_000, 1_000),  # 1,266,000
        expense_landscaping=months(40_000, 700),  # 526,200
    )
    adopt(
        admin,
        books,
        "2024-07",
        operating_assessment_revenue=months(90_000, 500),  # 1,113,000
        expense_landscaping=equal_months(45_000),  # 540,000
    )
    for period in ("2025-01", "2025-02", "2025-03", "2025-04", "2025-05", "2025-06"):
        close(admin, association_id, period)
    # July does not close until the year before it is closed.
    executed(
        "close_fiscal_year",
        {"association_id": str(association_id), "fiscal_year": "2024-07"},
        admin,
    )
    for period in ("2025-07", "2025-08"):
        close(admin, association_id, period)
    reader = reader_of(world, {unit_id: LONG_AGO})
    both = [
        {"first_month": "2024-07", "last_month": "2025-06"},
        {"first_month": "2025-07", "last_month": "2026-06"},
    ]

    # With no year named: the year from July 2025, which has begun.
    body = read(reader.client, association_id)
    year = body["year"]
    assert body["years"] == both
    assert (year["first_month"], year["last_month"]) == ("2025-07", "2026-06")
    assert year["adopted_on"] == "2025-07-01"
    assert year["previous"] == {"first_month": "2024-07"}
    assert year["through"] == {
        "label": "2025-08",
        "first_day": "2025-08-01",
        "last_day": "2025-08-31",
    }
    lines = lines_by_code(body)
    # July and August: 8,500 and 8,500, and not May's or June's 8,000.
    assert lines["4000"] == (1_266_000, 1_113_000, 153_000, 17_000)
    assert lines["4500"] == (0, 0, 0, 5_000)
    # August's 300: neither June's 1,000 nor September's 5,555.
    assert lines["6100"] == (526_200, 540_000, -13_800, 300)
    assert lines["6200"] == (0, 0, 0, 700)
    assert totals(body) == {
        ("operating", "comes_in"): (1_266_000, 1_113_000, 153_000, 17_000),
        ("operating", "pays_for"): (526_200, 540_000, -13_800, 1_000),
        ("reserve", "comes_in"): (0, 0, 0, 5_000),
        ("reserve", "pays_for"): (0, 0, 0, 0),
    }
    # The charges due in July, August and September, and not June's.
    (listed,) = body["homes"]
    assert listed["charges"] == [_charges(11_000, 2_500, 3)]
    assert read(reader.client, association_id, "2025-07") == body

    # The year from July 2024, by name: its latest closed month is June
    # 2025, though July and August 2025 are closed too.
    body = read(reader.client, association_id, "2024-07")
    year = body["year"]
    assert body["years"] == both
    assert (year["first_month"], year["last_month"]) == ("2024-07", "2025-06")
    assert year["adopted_on"] == "2024-07-01"
    assert year["previous"] is None
    assert year["through"] == {
        "label": "2025-06",
        "first_day": "2025-06-01",
        "last_day": "2025-06-30",
    }
    lines = lines_by_code(body)
    # May and June: 8,000 and 8,000.
    assert lines["4000"] == (1_113_000, None, None, 16_000)
    assert lines["4500"] == (0, None, None, 4_000)
    assert lines["6100"] == (540_000, None, None, 1_000)
    assert lines["6200"] == (0, None, None, 0)
    # The charges due in May and June, and not July's.
    (listed,) = body["homes"]
    assert listed["charges"] == [_charges(10_000, 2_000, 2)]

    # A year is named by its July: a January names none, nor does a June.
    for first_month in ("2025-01", "2025-06", "2026-07", "2023-07"):
        response = ask(reader.client, association_id, first_month)
        assert (response.status_code, response.json()) == (404, NO_BUDGET)


# --- Criterion 1: who may read --------------------------------------------------------


@pytest.mark.django_db
def test_an_association_not_owned_is_one_404(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=criterion 1: an owner reads the reading for an association
    in which they own a home today, and is answered one and the same 404
    for an association in which they own none, for one in which their
    ownership ended yesterday, for one in which it ended today, for an
    association of another company and for an id that names nothing,
    whatever `first_month` says: with none, with one that names a budget
    of that association and with one that names none;
    fails_when=any of them is answered 200, the body or the status differs
    by the reason or by the year asked for, so that an owner could tell
    which years another association has a budget for, or the owner of a
    home is refused;
    no_claim=four associations of one company with the same two budgets,
    the fixture's association of a second company, which has a budget of
    2025, and one made-up id.
    """
    admin = world.admin
    today = read_today()

    def budgeted() -> UUID:
        books = new_books(admin)
        adopt(admin, books, "2025-01")
        adopt(admin, books, "2024-01")
        return books.association_id

    mine, former, never, earlier = budgeted(), budgeted(), budgeted(), budgeted()
    sold = world.fresh_unit(former)
    gone = world.fresh_unit(earlier)
    neighbour = new_owner(world, association_id=never)
    reader = reader_of(
        world, {world.fresh_unit(mine): LONG_AGO, sold: LONG_AGO, gone: LONG_AGO}
    )
    # The reader's ownership of the second home ends today: an ownership
    # that ends today is over. That of the third ended yesterday.
    set_owners(admin, sold, [neighbour.person_id], today.iso)
    set_owners(admin, gone, [neighbour.person_id], today.plus(-1))
    theirs = two_companies.b.association_ids[0]

    assert read(reader.client, mine)["year"]["first_month"] == "2025-01"
    assert read(reader.client, mine, "2024-01")["year"]["first_month"] == "2024-01"

    cases = {
        "no home in it": never,
        "the ownership ended yesterday": earlier,
        "the ownership ended today": former,
        "another company's": theirs,
        "an id that names nothing": uuid4(),
    }
    answers = set()
    # No year; a year the three of this company and the other company's
    # have a budget of; a year the three have a budget of and the other
    # company's has not; a year none has a budget of; a month that is no
    # first month.
    for reason, association_id in cases.items():
        for first_month in (None, "2025-01", "2024-01", "2023-01", "2025-02"):
            response = ask(reader.client, association_id, first_month)
            assert response.status_code == 404, (reason, first_month)
            assert response.json() == NOT_FOUND, (reason, first_month)
            assert NO_STORE in response.headers["Cache-Control"], reason
            answers.add(
                (
                    response.status_code,
                    response.content,
                    response.headers["Content-Type"],
                )
            )
    assert len(answers) == 1

    # Each of them is there to be read by an owner of a home of it: the
    # neighbour, who owns a home of the third and, from today, the home the
    # reader sold; and the other company's owner.
    set_company(world.company.id)
    neighbours = signed_up(world, neighbour)
    for association_id in (never, former, earlier):
        for first_month in ("2025-01", "2024-01"):
            body = read(neighbours, association_id, first_month)
            assert body["year"]["first_month"] == first_month
    (bought,) = read(neighbours, former)["homes"]
    assert (bought["unit"]["id"], bought["owned_since"]) == (str(sold), today.iso)
    (before,) = read(neighbours, earlier)["homes"]
    assert (before["unit"]["id"], before["owned_since"]) == (
        str(gone),
        today.plus(-1),
    )
    assert ask(neighbours, mine).status_code == 404
    their_owner = signed_in(two_companies.b.id, two_companies.b.owner_email, PASSWORD)
    assert read(their_owner, theirs, "2025-01")["years"] == [
        {"first_month": "2025-01", "last_month": "2025-12"}
    ]
    no_year = ask(their_owner, theirs, "2024-01")
    assert (no_year.status_code, no_year.json()) == (404, NO_BUDGET)
    for association_id in (mine, former, never, earlier):
        refused = ask(their_owner, association_id, "2025-01")
        assert (refused.status_code, refused.json()) == (404, NOT_FOUND)


# --- Criterion 2: a staff session, the mark, a large figure, no writing ---------------


@pytest.mark.django_db
def test_a_staff_session_is_refused_and_every_answer_is_marked_not_to_be_stored(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=criterion 2: a staff session, an admin's and a read-only
    member's, is refused the reading with 401, as no session is, and every
    answer of the reading says `no-store` in `Cache-Control`: its 200, its
    401 with no session and with a staff session, its 404 of an
    association not owned and of a year with no budget, its 422 for an
    association owned and for one not owned, and its 500; a `first_month`
    that is no month is 422 whoever owns what;
    fails_when=a staff session is answered anything but 401, any of those
    answers lacks the mark, or something that is no month is answered
    another status than 422 to an owner;
    no_claim=one association owned and one not; that an owner's session
    opens no staff endpoint is held in test_signin.py, by the schema's
    list.
    """
    admin = world.admin
    books = new_books(admin)
    adopt(admin, books, "2025-01")
    elsewhere = new_books(admin)
    adopt(admin, elsewhere, "2025-01")
    mine, not_mine = books.association_id, elsewhere.association_id
    reader = reader_of(world, {world.fresh_unit(mine): LONG_AGO})
    client = reader.client
    seen: set[int] = set()

    def marked(response: Any, status: int, body: Json | None = None) -> None:
        assert response.status_code == status, response.content
        assert NO_STORE in response.headers.get("Cache-Control", ""), status
        if body is not None:
            assert response.json() == body
        seen.add(status)

    # 200, with a year named and with none.
    marked(ask(client, mine), 200)
    marked(ask(client, mine, "2025-01"), 200)
    # 401 with no session, whatever is asked for.
    for first_month in (None, "2025-01", "2024-01", "2025-13"):
        marked(ask(ApiClient(), mine, first_month), 401, UNAUTHORIZED)
    # 401 with a staff session of the association's own company.
    for role in ("admin", "read_only"):
        staff = world.client(role)
        for association_id in (mine, not_mine, world.association_id):
            for first_month in (None, "2025-01", "2024-01", "2025-13"):
                marked(ask(staff, association_id, first_month), 401, UNAUTHORIZED)
        # The session is one that opens the staff's own endpoints.
        assert staff.get("/api/me").status_code == 200
    # The two 404s.
    marked(ask(client, not_mine), 404, NOT_FOUND)
    marked(ask(client, mine, "2024-01"), 404, NO_BUDGET)
    # 422 for something that is no month, of an association owned, of one
    # not owned and of an id that names nothing; and for an id that is no
    # id.
    for association_id in (mine, not_mine, uuid4()):
        for no_month in NO_MONTHS:
            response = ask(client, association_id, no_month)
            marked(response, 422)
            assert isinstance(response.json()["detail"], list), no_month
    marked(ask(client, "not-an-id"), 422)
    marked(ask(client, "not-an-id", "2025-01"), 422)
    # 500: the year's assessments come to 1,266,000, the largest figure.
    monkeypatch.setattr(portal_api, "MAX_SAFE_CENTS", 1_265_999)
    marked(ask(client, mine), 500, TOO_LARGE)
    monkeypatch.setattr(portal_api, "MAX_SAFE_CENTS", 1_266_000)
    marked(ask(client, mine), 200)
    assert seen == {200, 401, 404, 422, 500}


@pytest.mark.django_db
def test_a_figure_too_large_is_not_sent(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=criterion 2: an answer whose largest figure is above
    `MAX_SAFE_CENTS` is not sent: the reading answers 500 with "figure too
    large", marked not to be stored, where the largest is a budget figure,
    where it is a year so far below zero, whose sign is dropped, and where
    it is a charge's amount; with the limit at the largest figure itself it
    answers 200;
    fails_when=the limit is not checked, a kind of figure is not looked
    at, a figure below zero is held against the limit with its sign, or
    the limit refuses a figure equal to it;
    no_claim=three associations, in each of which one kind of figure is
    the largest; the limit is replaced in the portal's module, as the
    home's own test replaces it.
    """
    admin = world.admin

    # A budget figure: assessments of 12,000 over the year, and a charge
    # of 500.
    budget = new_books(admin)
    adopt(admin, budget, "2025-01", operating_assessment_revenue=equal_months(1_000))
    budget_home = world.fresh_unit(budget.association_id)
    bill(admin, budget_home, "2025-01", "2025-01-01", 500, 100)

    # A year so far below zero: 5,000 of interest taken back out of the
    # reserve cash in January, which is closed, beside a budget of 12 cents
    # and 900 spent on the pool.
    so_far = new_books(admin, operating=100_000, reserve=200_000)
    adopt(admin, so_far, "2025-01", operating_assessment_revenue=equal_months(1))
    general_entry(
        admin, so_far, "2025-01-03", "reserve_interest_income", "reserve_cash", 5_000
    )
    general_entry(admin, so_far, "2025-01-22", "expense_pool", "operating_cash", 900)
    close(admin, so_far.association_id, "2025-01")
    so_far_home = world.fresh_unit(so_far.association_id)

    # A charge's amount: 7,000 billed to the home, beside a budget of 12
    # cents and no closed month.
    charge = new_books(admin)
    adopt(admin, charge, "2025-01", operating_assessment_revenue=equal_months(1))
    charge_home = world.fresh_unit(charge.association_id)
    bill(admin, charge_home, "2025-01", "2025-01-01", 7_000, 0)

    reader = reader_of(
        world, dict.fromkeys((budget_home, so_far_home, charge_home), LONG_AGO)
    )
    client = reader.client

    # What each answer holds, so that the largest is the figure named.
    body = read(client, budget.association_id)
    assert lines_by_code(body)["4000"] == _alone(12_000)
    assert body["homes"][0]["charges"] == [_charges(500, 100, 1)]
    body = read(client, so_far.association_id)
    assert lines_by_code(body)["4000"] == (12, None, None, 0)
    assert lines_by_code(body)["4600"] == (0, None, None, -5_000)
    assert lines_by_code(body)["6110"] == (0, None, None, 900)
    assert totals(body)["reserve", "comes_in"] == (0, None, None, -5_000)
    assert body["homes"][0]["charges"] == []
    body = read(client, charge.association_id)
    assert lines_by_code(body)["4000"] == _alone(12)
    assert body["homes"][0]["charges"] == [_charges(7_000, 0, 1)]

    for what, association_id, largest in (
        ("a budget figure", budget.association_id, 12_000),
        ("a year so far below zero", so_far.association_id, 5_000),
        ("a charge's amount", charge.association_id, 7_000),
    ):
        monkeypatch.setattr(portal_api, "MAX_SAFE_CENTS", largest)
        assert ask(client, association_id).status_code == 200, what
        monkeypatch.setattr(portal_api, "MAX_SAFE_CENTS", largest - 1)
        too_large = ask(client, association_id)
        assert too_large.status_code == 500, what
        assert too_large.json() == TOO_LARGE, what
        assert NO_STORE in too_large.headers["Cache-Control"], what


@pytest.mark.django_db
def test_the_reading_writes_nothing(world: World) -> None:
    """protects=criterion 2: the reading reads: over a 200, with a year
    named and with none, no row of `audit_entry` and no row of any fenced
    table changes, and no statement but the session's own changes a row,
    names the audit log or takes a lock;
    fails_when=a row of a fenced table is added, changed or removed over a
    reading, or the reading sends a statement that changes a row outside
    the session's table, reads or writes `audit_entry`, or locks a row;
    no_claim=the fixture of criterion 3, whose reading takes every path: a
    year before, a closed month and charges; the login's `last_login` is
    among the rows held, and a reading does not move it.
    """
    years = _two_years(world)
    association_id = years.books.association_id
    client = years.reader.client
    # Read once before, so that nothing a first request does is counted.
    read(client, association_id)

    set_company(world.company.id)
    before = table_rows()
    assert "audit_entry" in before and len(before["audit_entry"]) > 50
    assert len(before["ledger_budget_line"]) >= 12 * 18
    with CaptureQueriesContext(connection) as captured:
        latest = read(client, association_id)
        earlier = read(client, association_id, "2024-01")
    assert latest["year"]["through"] is not None and latest["homes"][0]["charges"]
    assert earlier["year"]["first_month"] == "2024-01"
    set_company(world.company.id)
    assert table_rows() == before

    statements = [query["sql"] for query in captured.captured_queries]
    assert len(statements) > 10
    written = [sql for sql in statements if sql.lstrip().upper().startswith(CHANGING)]
    # The session is the only thing a read may touch.
    assert all("django_session" in sql for sql in written), written
    for sql in statements:
        assert "audit_entry" not in sql, sql
        assert "FOR UPDATE" not in sql.upper(), sql
        assert "FOR NO KEY UPDATE" not in sql.upper(), sql
        assert "FOR SHARE" not in sql.upper(), sql


# --- Criterion 8: what was billed to the reader's own homes ---------------------------


@pytest.mark.django_db
def test_a_new_owner_reads_none_of_an_earlier_owners_charges(world: World) -> None:
    """protects=criterion 8 and portal rule 5: on a home that changed hands
    on the first of June, with charges due on the first of each month, the
    new owner reads the charges due from that day alone, the one due on
    that very day among them, and `owned_since` is that day; an owner who
    held a like home all year reads all twelve;
    fails_when=a charge due before the reader's first day is in a group,
    the charge due on their first day is left out, or `owned_since` is
    another day;
    no_claim=one change of owner, in one association; the earlier owner's
    own reading is not asked, since they own nothing today.
    """
    admin = world.admin
    books = new_books(admin)
    association_id = books.association_id
    adopt(admin, books, "2025-01")
    sold, kept = world.fresh_unit(association_id), world.fresh_unit(association_id)
    seller = new_person(admin, new_email("seller"))
    set_owners(admin, sold, [seller], "2025-01-01")
    # Both homes: 30,000 on the first of each month to May, 6,000 of it
    # for the reserve fund, and 32,000 from June, 7,000 of it.
    for unit_id in (sold, kept):
        for month in range(1, 13):
            amount, reserve = (30_000, 6_000) if month < 6 else (32_000, 7_000)
            period = f"2025-{month:02d}"
            bill(admin, unit_id, period, f"{period}-01", amount, reserve)
    buyer = reader_of(world, {sold: "2025-06-01"})
    stayer = reader_of(world, {kept: LONG_AGO})

    (bought,) = read(buyer.client, association_id, "2025-01")["homes"]
    assert bought["unit"]["id"] == str(sold)
    assert bought["owned_since"] == "2025-06-01"
    # June to December: seven, the charge due on the day of the sale among
    # them, and none of the five before.
    assert bought["charges"] == [_charges(32_000, 7_000, 7)]

    (held,) = read(stayer.client, association_id, "2025-01")["homes"]
    assert held["unit"]["id"] == str(kept)
    assert held["owned_since"] == LONG_AGO
    assert held["charges"] == [_charges(30_000, 6_000, 5), _charges(32_000, 7_000, 7)]


@pytest.mark.django_db
def test_a_charge_due_tomorrow_is_in_no_group(world: World) -> None:
    """protects=criterion 8: `charges` holds what is due on or before the
    database's date: a charge due today is counted and one due tomorrow is
    in no group, though both are due in the year in view;
    fails_when=a charge dated after today is counted, or the charge due
    today is left out;
    no_claim=an association whose fiscal year starts in the month that
    holds today, so that today and tomorrow are both in the year in view
    on whatever day the test runs; no clock is set.
    """
    admin = world.admin
    today = read_today()
    this_month = today.iso[:7]
    association_id = UUID(
        executed(
            "create_association",
            {
                "name": f"Budget Association {uuid4().hex[:8]}",
                "kind": "hoa",
                "state": "TX",
                "fiscal_year_start_month": today.date.month,
            },
            admin,
        )["association_id"]
    )
    executed("set_up_ledger", set_up_payload(association_id, this_month), admin)
    adopt(admin, books_of(association_id), this_month)
    unit_id = world.fresh_unit(association_id)
    bill(admin, unit_id, this_month, today.iso, 10_000, 2_000)
    bill(admin, unit_id, this_month[:4], today.plus(1), 5_000, 1_000)
    reader = reader_of(world, {unit_id: LONG_AGO})

    body = read(reader.client, association_id)
    # The year began this month, and runs for twelve: tomorrow is in it.
    assert body["year"]["first_month"] == this_month
    assert this_month <= today.plus(1)[:7] <= body["year"]["last_month"]
    (listed,) = body["homes"]
    assert listed["charges"] == [_charges(10_000, 2_000, 1)]


@pytest.mark.django_db
def test_the_day_handed_in_is_counted_itself(world: World) -> None:
    """protects=criteria 5, 7 and 8, at the day itself: the reading's own
    function, which the endpoint hands the database's date, takes a year
    whose first day is that day as begun, and a charge due on that day as
    billed;
    fails_when=a year that begins on the day handed in is passed over for
    the year before, a year is in view the day before it begins, a charge
    due on the day handed in is left out, or one due the day after is
    counted;
    no_claim=`dues.assessments` and `dues.year_in_view` asked with days of
    the test's choosing, on the fixture of criterion 3; that the endpoint
    hands in the database's date is held by the test of a charge due
    tomorrow; no clock is set.
    """
    years = _two_years(world)
    association_id = years.books.association_id
    set_company(world.company.id)
    homes = [dues.Home(years.unit_id, _label(years.unit_id), day(LONG_AGO))]

    def asked_on(text: str) -> tuple[str, list[Json]]:
        """The year in view and the home's charges, as of a day."""
        body = dues.assessments(association_id, "Any name", homes, None, day(text))
        return body["year"]["first_month"], body["homes"][0]["charges"]

    january = [_charges(30_000, 6_000, 1)]
    february = [_charges(30_000, 6_000, 2)]
    march = [_charges(30_000, 6_000, 2), _charges(31_000, 6_500, 1)]
    april = [_charges(30_000, 6_000, 2), _charges(31_000, 6_500, 2)]
    # No year has begun: the earliest. Then 2024, from its first day to its
    # last, and 2025 from its first day, with the charge due that day.
    assert asked_on("2023-12-31") == ("2024-01", [])
    assert asked_on("2024-01-01") == ("2024-01", [])
    assert asked_on("2024-12-31") == ("2024-01", [])
    assert asked_on("2025-01-01") == ("2025-01", january)
    assert asked_on("2025-01-31") == ("2025-01", january)
    assert asked_on("2025-02-01") == ("2025-01", february)
    assert asked_on("2025-02-28") == ("2025-01", february)
    assert asked_on("2025-03-01") == ("2025-01", march)
    assert asked_on("2025-03-31") == ("2025-01", march)
    assert asked_on("2025-04-01") == ("2025-01", april)
    assert asked_on("2031-06-15") == ("2025-01", april)

    # The rule by itself, on years that start in July.
    first, second, third = (day(f"{year}-07-01") for year in (2024, 2025, 2026))
    listed = [first, second, third]
    for asked, in_view in (
        ("2024-06-30", first),
        ("2024-07-01", first),
        ("2025-06-30", first),
        ("2025-07-01", second),
        ("2026-06-30", second),
        ("2026-07-01", third),
        ("2040-01-01", third),
    ):
        assert dues.year_in_view(listed, day(asked)) == in_view, asked
    assert dues.year_in_view([], day("2025-07-01")) is None


@pytest.mark.django_db
def test_a_charge_due_on_the_first_or_the_last_day_of_a_year_is_of_that_year(
    world: World,
) -> None:
    """protects=criterion 8: `charges` holds what is due from the year's
    first day to its last, both included: a charge due on the last day of a
    fiscal year is of that year, and one due the day after, the next year's
    first day, is of the next;
    fails_when=the last day or the first day of a year is left out of it,
    or the first day of the next year is counted in the year before;
    no_claim=one home of an association whose year starts in July, and two
    charges a day apart; no month is closed.
    """
    admin = world.admin
    books = july_books(admin)
    association_id = books.association_id
    adopt(admin, books, "2024-07")
    adopt(admin, books, "2025-07")
    unit_id = world.fresh_unit(association_id)
    bill(admin, unit_id, "2025-Q2", "2025-06-30", 9_000, 900)
    bill(admin, unit_id, "2025-07", "2025-07-01", 11_000, 2_500)
    reader = reader_of(world, {unit_id: LONG_AGO})

    (earlier,) = read(reader.client, association_id, "2024-07")["homes"]
    assert earlier["charges"] == [_charges(9_000, 900, 1)]
    (later,) = read(reader.client, association_id, "2025-07")["homes"]
    assert later["charges"] == [_charges(11_000, 2_500, 1)]


@pytest.mark.django_db
def test_each_home_is_read_from_its_own_first_day_in_the_homes_own_order(
    world: World,
) -> None:
    """protects=criterion 8: an owner of several homes of one association
    reads each from its own first day, an owner of homes in two
    associations reads in each the homes of that association alone, and
    the homes stand as `GET /api/portal/units` lists them: by label, by
    code point, then by id;
    fails_when=a home's charges are counted from another home's first day,
    a home of another association is listed, a home with nothing billed is
    left out, the homes stand by id, by the order they were made in or by
    a collation that puts `a1` before `W10` or `W9` before `W10`, or the
    statement that reads the homes does not ask for the order by code
    point;
    no_claim=three homes in one association and one in a second; homes
    made in another order than their labels stand in; on this project's
    database image text is ordered by code point anyway, so the collation
    is held on the words of the statement and not on its rows.
    """
    admin = world.admin
    first, second = new_books(admin), new_books(admin)
    adopt(admin, first, "2025-01")
    adopt(admin, second, "2025-01")
    # Made in this order: by code point `W10` stands before `W9`, and both
    # before `a1`.
    lower = home(world, first.association_id, "a1")
    nine = home(world, first.association_id, "W9")
    ten = home(world, first.association_id, "W10")
    elsewhere = home(world, second.association_id, "W5")
    assert sorted([lower, nine, ten]) == [lower, nine, ten]

    # `W9`, owned all along: two charges of 30,000.
    bill(admin, nine, "2025-01", "2025-01-01", 30_000, 6_000)
    bill(admin, nine, "2025-02", "2025-02-01", 30_000, 6_000)
    # `W10`, another person's until March 1: their 20,000 of February, and
    # 21,000 in March and in April.
    set_owners(admin, ten, [new_person(admin, new_email("earlier"))], "2025-01-01")
    bill(admin, ten, "2025-02", "2025-02-01", 20_000, 0)
    bill(admin, ten, "2025-03", "2025-03-01", 21_000, 0)
    bill(admin, ten, "2025-04", "2025-04-01", 21_000, 0)
    # The home of the second association, owned from February 1: 9,000 due
    # in January, before that, and 9,500 in February.
    bill(admin, elsewhere, "2025-01", "2025-01-01", 9_000, 900)
    bill(admin, elsewhere, "2025-02", "2025-02-01", 9_500, 950)
    reader = reader_of(
        world,
        {
            lower: LONG_AGO,
            nine: LONG_AGO,
            ten: "2025-03-01",
            elsewhere: "2025-02-01",
        },
    )
    client = reader.client

    in_first = read(client, first.association_id)["homes"]
    assert in_first == [
        {
            "unit": {"id": str(ten), "label": "W10"},
            "owned_since": "2025-03-01",
            "charges": [_charges(21_000, 0, 2)],
        },
        {
            "unit": {"id": str(nine), "label": "W9"},
            "owned_since": LONG_AGO,
            "charges": [_charges(30_000, 6_000, 2)],
        },
        {
            "unit": {"id": str(lower), "label": "a1"},
            "owned_since": LONG_AGO,
            "charges": [],
        },
    ]
    in_second = read(client, second.association_id)["homes"]
    assert in_second == [
        {
            "unit": {"id": str(elsewhere), "label": "W5"},
            "owned_since": "2025-02-01",
            "charges": [_charges(9_500, 950, 1)],
        }
    ]

    # The order, and each first day, are the home's own reading's.
    units = client.get("/api/portal/units")
    assert units.status_code == 200
    items = units.json()["items"]
    assert len(items) == 4
    for association_id, homes in (
        (first.association_id, in_first),
        (second.association_id, in_second),
    ):
        assert [
            (item["unit"]["id"], item["unit"]["label"], item["owned_since"])
            for item in items
            if item["association"]["id"] == str(association_id)
        ] == [
            (listed["unit"]["id"], listed["unit"]["label"], listed["owned_since"])
            for listed in homes
        ]

    # On this project's database image the order of text is already by
    # code point, so the rows above cannot tell whether the statement asks
    # for it: the words of the one statement that reads the homes do.
    with CaptureQueriesContext(connection) as captured:
        read(client, first.association_id)
    (homes_sql,) = [
        query["sql"]
        for query in captured.captured_queries
        if 'FROM "unit"' in query["sql"]
    ]
    assert homes_sql.count("ORDER BY") == 1
    assert " ".join(homes_sql.split("ORDER BY")[1].split()) == (
        '"unit"."label" COLLATE "C" ASC, "unit"."id" ASC'
    )


@pytest.mark.django_db
def test_the_groups_stand_by_earliest_due_date_then_amount_then_reserve_part(
    world: World,
) -> None:
    """protects=criterion 8: a home's charges are grouped by amount and
    reserve part, each group with how many it holds, and the groups stand
    by the earliest day one of the group is due, then by amount, then by
    reserve part;
    fails_when=charges of one amount and two reserve parts are one group,
    a count is wrong, or the groups stand by amount first, by their latest
    due date, by reserve part before amount, by their count or as they
    were billed;
    no_claim=one home with seven charges in five groups; three charges of
    one home share a due date, under the three forms of a period's label.
    """
    admin = world.admin
    books = new_books(admin)
    association_id = books.association_id
    adopt(admin, books, "2025-01")
    unit_id = world.fresh_unit(association_id)
    # Billed in another order than the groups stand in.
    for period_label, due_date, amount_cents, reserve_cents in (
        ("2025-05", "2025-05-01", 30_000, 6_000),
        ("2025", "2025-03-01", 25_000, 0),
        ("2025-04", "2025-04-01", 20_000, 5_000),
        ("2025-03", "2025-03-01", 20_000, 5_000),
        ("2025-Q1", "2025-03-01", 20_000, 1_000),
        ("2025-02", "2025-02-01", 40_000, 10_000),
        ("2025-01", "2025-01-01", 30_000, 6_000),
    ):
        bill(admin, unit_id, period_label, due_date, amount_cents, reserve_cents)
    reader = reader_of(world, {unit_id: LONG_AGO})

    (listed,) = read(reader.client, association_id, "2025-01")["homes"]
    assert listed["charges"] == [
        # Earliest on January 1, though its other charge is the latest of
        # all, due May 1, and though three groups are of smaller amounts.
        _charges(30_000, 6_000, 2),
        # February 1: the largest amount, and not last.
        _charges(40_000, 10_000, 1),
        # Three groups whose earliest charge is due March 1. The smaller
        # amount first; of two of one amount, the smaller reserve part.
        _charges(20_000, 1_000, 1),
        _charges(20_000, 5_000, 2),
        # The larger amount, though its reserve part is the smallest.
        _charges(25_000, 0, 1),
    ]


def test_the_groups_are_put_in_order_whatever_order_their_rows_come_in() -> None:
    """protects=criterion 8: the groups of a home's charges stand by the
    earliest day one of the group is due, then by amount, then by reserve
    part, in whatever order the statement's rows come. The statement puts
    its rows in no order, and a database may hand them back by their
    group's own columns, which would hide a part of the order that the code
    left out: with the reserve part taken out of the order the test above
    still passed;
    fails_when=the earliest due date, the amount or the reserve part is
    left out of the order, or one of them is taken before the one it comes
    after, for any of the 120 orders five rows can come in;
    no_claim=the function that puts the rows in order, on rows the test
    hands it; that the reading sends its groups through it is the test
    above's, and the count of a group plays no part in the order.
    """
    unit_id = uuid4()
    in_order = [
        # Earliest on January 1, though three groups are of smaller amounts.
        (unit_id, 30_000, 6_000, 2, day("2025-01-01")),
        # February 1: the largest amount, and not last.
        (unit_id, 40_000, 10_000, 1, day("2025-02-01")),
        # Three whose earliest charge is due March 1. The smaller amount
        # first; of two of one amount, the smaller reserve part, though it
        # holds more charges.
        (unit_id, 20_000, 1_000, 3, day("2025-03-01")),
        (unit_id, 20_000, 5_000, 2, day("2025-03-01")),
        # The larger amount, though its reserve part is the smallest.
        (unit_id, 25_000, 0, 1, day("2025-03-01")),
    ]
    orders = list(itertools.permutations(in_order))
    assert len(orders) == 120
    for rows in orders:
        assert dues.groups_in_order(list(rows)) == in_order, rows


# --- Criterion 9: how many statements -------------------------------------------------


def _statements(client: ApiClient, association_id: UUID) -> list[str]:
    """Every statement one reading of 2025 sends."""
    with CaptureQueriesContext(connection) as captured:
        read(client, association_id, "2025-01")
    return [query["sql"] for query in captured.captured_queries]


def _reading(statements: list[str], table: str) -> int:
    """How many of the statements name a table."""
    return sum(1 for sql in statements if table in sql)


def _own(statements: list[str]) -> list[str]:
    """The statements of a request that are the endpoint's own: all but the
    five an owner's session sends around them."""
    return [sql for sql in statements if not any(mark in sql for mark in AROUND)]


@pytest.mark.django_db
def test_the_statements_do_not_grow_with_the_accounts_the_charges_or_the_homes(
    world: World,
) -> None:
    """protects=criterion 9: the reading sends the same number of
    statements for a budget of one account and of sixteen, for a home of
    two charges and of twelve, and for one home and two, the number written
    out here: one more with a closed month of the year than without, the
    income statement's one;
    fails_when=a statement is sent for each account, each line, each home
    or each charge, the budgets' lines or the charges are read by more
    than one statement, or the number moves from the one written here;
    no_claim=statements counted on one connection around one request: 8
    of the reading's own with no month closed and 9 with one, and 13 and 14
    with the five an owner's session sends around them; no time is
    measured.
    """
    admin = world.admin
    roles = [
        account.role for account in ACCOUNTS if account.type in ("revenue", "expense")
    ]
    assert len(roles) == 16

    # A budget of one account, and a home of two charges.
    small = new_books(admin)
    adopt(admin, small, "2025-01", operating_assessment_revenue=equal_months(1_000))
    small_home = world.fresh_unit(small.association_id)
    # A budget of sixteen accounts, and homes of twelve charges, of twelve
    # and of two.
    large = new_books(admin)
    adopt(
        admin,
        large,
        "2025-01",
        **{role: months(1_000 + number, number) for number, role in enumerate(roles)},
    )
    large_home, second, third = (
        world.fresh_unit(large.association_id) for _ in range(3)
    )
    for unit_id, charges in (
        (small_home, 2),
        (large_home, 12),
        (second, 12),
        (third, 2),
    ):
        for month in range(1, charges + 1):
            period = f"2025-{month:02d}"
            bill(admin, unit_id, period, f"{period}-01", 30_000 + month, 6_000)
    one = reader_of(world, {small_home: LONG_AGO, large_home: LONG_AGO})
    two = reader_of(world, {second: LONG_AGO, third: "2025-02-01"})

    def counted(expected: int, own: int, journal: int) -> None:
        readings = {
            "one account, two charges": _statements(one.client, small.association_id),
            "sixteen accounts, twelve charges": _statements(
                one.client, large.association_id
            ),
            "sixteen accounts, two homes": _statements(
                two.client, large.association_id
            ),
        }
        for what, statements in readings.items():
            sent = "\n".join([what, *(sql.strip()[:90] for sql in statements)])
            assert len(statements) == expected, sent
            assert len(_own(statements)) == own, sent
            # One statement for every line of both budgets, one for the
            # charges of every home, and the income statement's one where
            # a month is closed, which reads the journal and the budget's
            # lines too.
            assert _reading(statements, "owner_charge") == 1, what
            assert _reading(statements, "journal_line") == journal, what
            assert _reading(statements, "ledger_budget_line") == 1 + journal, what

    # What the readings hold, so that the counts are of what they say.
    body = read(one.client, small.association_id, "2025-01")
    assert sum(1 for line in lines_by_code(body).values() if line[0]) == 1
    assert [group["count"] for group in body["homes"][0]["charges"]] == [1, 1]
    body = read(one.client, large.association_id, "2025-01")
    assert sum(1 for line in lines_by_code(body).values() if line[0]) == 16
    assert len(body["homes"][0]["charges"]) == 12
    body = read(two.client, large.association_id, "2025-01")
    assert sorted(len(listed["charges"]) for listed in body["homes"]) == [1, 12]

    counted(STATEMENTS_NO_MONTH_CLOSED, OWN_NO_MONTH_CLOSED, journal=0)
    for books in (small, large):
        close(admin, books.association_id, "2025-01")
    counted(STATEMENTS_WITH_A_MONTH_CLOSED, OWN_WITH_A_MONTH_CLOSED, journal=1)
    assert (OWN_NO_MONTH_CLOSED, OWN_WITH_A_MONTH_CLOSED) == (8, 9)
    assert (STATEMENTS_NO_MONTH_CLOSED, STATEMENTS_WITH_A_MONTH_CLOSED) == (13, 14)
