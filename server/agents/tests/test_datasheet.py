"""The data sheet (A6-2): the figures the lender questionnaire agent is
given, on books built by commands in the test. What each figure must be is
worked out here, from what was posted and recorded."""

import datetime
from typing import Any
from uuid import UUID

import pytest

from actions.tests.world import World, table_rows
from agents import datasheet
from agents.datasheet import Figure, data_sheet, dollars, hundredths
from agents.tests.lender_support import Desk, build_desk
from conftest import executed
from ledger.models import Period
from ledger.statements import receivables_aging
from ledger.tests.books import Books, new_books
from world import questions

Json = dict[str, Any]

# The table "The data sheet" of the spec: name, text, to be confirmed.
TABLE = [
    ("as_of_date", "Figures as of", False),
    ("association_kind", "Kind of association", False),
    ("units_total", "Homes in the association", False),
    ("units_owner_occupied", "Homes where an owner lives", True),
    ("units_rented", "Homes lived in by someone who is not an owner", True),
    ("units_vacant", "Homes with no one recorded as living there", True),
    ("largest_owner_units", "Most homes owned by one person", True),
    ("operating_cash", "Cash in the operating account", False),
    ("reserve_cash", "Cash in the reserve account", False),
    ("reserve_fund_balance", "Reserve fund balance", False),
    ("owners_owed", "Assessments owed by owners", False),
    ("units_owing", "Homes that owe assessments", False),
    ("units_over_60_days", "Homes more than 60 days behind", False),
    ("owed_over_60_days", "Assessments more than 60 days overdue", False),
    ("budget_annual_assessments", "Assessments in this year's budget", False),
    ("budget_annual_reserve", "Reserve assessments in this year's budget", False),
    (
        "budget_reserve_share_percent",
        "Share of budgeted assessments that goes to reserves, in percent",
        False,
    ),
    ("unit_owed", "Owed by this home", False),
    ("unit_paid_ahead", "Paid ahead by this home", False),
    ("unit_latest_charge", "This home's latest assessment", False),
    ("unit_latest_charge_period", "Period of this home's latest assessment", False),
    (
        "special_charges_12_months",
        "Special assessments charged in the twelve months to that day",
        True,
    ),
]
BUDGET_FIGURES = [
    "budget_annual_assessments",
    "budget_annual_reserve",
    "budget_reserve_share_percent",
]
CHARGE_FIGURES = ["unit_latest_charge", "unit_latest_charge_period"]


@pytest.fixture
def desk(world: World) -> Desk:
    return build_desk(world)


def values(figures: list[Figure]) -> dict[str, str]:
    return {figure.name: figure.value for figure in figures}


def bill(
    desk: Desk, unit: UUID, label: str, due: str, cents: int, reserve: int
) -> None:
    executed(
        "bill_assessment",
        {
            "unit_id": str(unit),
            "period_label": label,
            "due_date": due,
            "amount_cents": cents,
            "reserve_cents": reserve,
        },
        desk.admin,
    )


def occupy(
    desk: Desk, command: str, unit: UUID, persons: list[UUID], start: str
) -> None:
    executed(
        command,
        {
            "unit_id": str(unit),
            "person_ids": [str(person) for person in persons],
            "start_date": start,
        },
        desk.admin,
    )


@pytest.mark.django_db
def test_data_sheet_figures(desk: Desk) -> None:
    """protects=each figure the agent is given is what the books and the
    records hold;
    fails_when=a figure is off, or an owner who left that day is counted;
    no_claim=hand-built books of one association.
    """
    home_101, home_102, home_103 = desk.unit_ids
    owner_1, tenant_2, owner_3 = desk.person_ids
    # February and March, on top of the desk's January. Home 101 is billed
    # 310.00 for February, of which 60.00 are the reserve share, and pays
    # 400.00 on the tenth: 90.00 stay paid ahead. Home 102, which never paid
    # its January, is billed 300.00 for March, with 50.00 of reserve share.
    bill(desk, home_101, "2025-02", "2025-02-01", 31_000, 6_000)
    executed(
        "record_owner_payment",
        {
            "unit_id": str(home_101),
            "received_date": "2025-02-10",
            "amount_cents": 40_000,
            "method": "check",
            "reference": "Desk check 2",
        },
        desk.admin,
    )
    bill(desk, home_102, "2025-03", "2025-03-01", 30_000, 5_000)
    # The unit records, on the month's last day itself. Home 101 is sold to
    # the tenant of 102: the old owner's record ends that day and the new
    # one's starts on it, and the old owner still lives there. The tenant
    # of 102 moves out that day. The owner of 103 moves in that day.
    occupy(desk, "set_ownership", home_101, [tenant_2], "2025-03-31")
    occupy(desk, "set_residency", home_102, [], "2025-03-31")
    occupy(desk, "set_residency", home_103, [owner_3], "2025-03-31")
    desk.close("2025-02")
    desk.close("2025-03")

    before = table_rows()
    march = data_sheet(desk.association_id, home_102, desk.period("2025-03"))
    # Each figure of the table has its name, its text word for word and its
    # mark, in the table's order.
    assert [
        (figure.name, figure.text, figure.to_be_confirmed) for figure in march
    ] == TABLE
    assert [figure.as_dict() for figure in march][2] == {
        "name": "units_total",
        "text": "Homes in the association",
        "value": "3",
        "to_be_confirmed": False,
    }
    # Each value, worked out from what was posted and recorded.
    assert values(march) == {
        "as_of_date": "2025-03-31",
        "association_kind": "hoa",
        "units_total": "3",
        # 103, whose owner moved in on the day. In 101 the one who lives
        # there no longer owns it on the day; in 102 nobody lives.
        "units_owner_occupied": "1",
        "units_rented": "1",
        "units_vacant": "1",
        # On the day each of the three homes has another owner.
        "largest_owner_units": "1",
        # 5,000.00 to start with, and the payments of 300.00 and 400.00.
        "operating_cash": "5700.00",
        "reserve_cash": "9000.00",
        # 9,000.00 to start with, and the reserve share of the four
        # assessments: 50.00, 50.00, 60.00 and 50.00.
        "reserve_fund_balance": "9210.00",
        # Home 102 owes its January and its March.
        "owners_owed": "600.00",
        "units_owing": "1",
        # Its January was due 89 days before the day.
        "units_over_60_days": "1",
        "owed_over_60_days": "300.00",
        # Twelve months of 750.00 and of 150.00.
        "budget_annual_assessments": "10800.00",
        "budget_annual_reserve": "1800.00",
        # 1,800 of 10,800 is 16.66 percent, rounded down.
        "budget_reserve_share_percent": "16.66",
        "unit_owed": "600.00",
        "unit_paid_ahead": "0.00",
        "unit_latest_charge": "300.00",
        "unit_latest_charge_period": "2025-03",
        "special_charges_12_months": "0.00",
    }
    # The home that paid ahead, and the home with no charge.
    paid_ahead = values(
        data_sheet(desk.association_id, home_101, desk.period("2025-03"))
    )
    assert (
        paid_ahead["unit_owed"],
        paid_ahead["unit_paid_ahead"],
        paid_ahead["unit_latest_charge"],
        paid_ahead["unit_latest_charge_period"],
    ) == ("0.00", "90.00", "310.00", "2025-02")
    no_charge = data_sheet(desk.association_id, home_103, desk.period("2025-03"))
    assert [figure.name for figure in no_charge] == [
        name for name, _, _ in TABLE if name not in CHARGE_FIGURES
    ]
    assert (values(no_charge)["unit_owed"], values(no_charge)["unit_paid_ahead"]) == (
        "0.00",
        "0.00",
    )

    # The month before, whose last day is before any of those changes: the
    # owner of 101 and 102 lives in 101, 102 is let, and nobody lives in 103.
    february = values(data_sheet(desk.association_id, home_102, desk.period("2025-02")))
    assert (
        february["as_of_date"],
        february["units_owner_occupied"],
        february["units_rented"],
        february["units_vacant"],
        february["largest_owner_units"],
    ) == ("2025-02-28", "1", "1", "1", "2")
    # In February the January of 102 was 58 days old: owed, and not yet
    # more than 60 days behind.
    assert (
        february["owners_owed"],
        february["units_owing"],
        february["units_over_60_days"],
        february["owed_over_60_days"],
        february["unit_latest_charge_period"],
        february["operating_cash"],
        february["reserve_fund_balance"],
    ) == ("300.00", "1", "0", "0.00", "2025-01", "5700.00", "9160.00")
    assert owner_1 != tenant_2

    # Reading it changes no row, and two readings are the same.
    assert data_sheet(desk.association_id, home_102, desk.period("2025-03")) == march
    assert table_rows() == before


@pytest.mark.django_db
def test_a_home_over_90_days_behind_is_among_those_over_60(desk: Desk) -> None:
    """The homes more than 60 days behind are those with a charge 61 to 90
    days old and those with one older than 90, and what is more than 60
    days overdue is the sum of the two ages. Home 102 never paid its
    January, due on 2025-01-01, and home 101 does not pay its February,
    due on 2025-02-01."""
    home_101, home_102, _ = desk.unit_ids
    bill(desk, home_101, "2025-02", "2025-02-01", 31_000, 6_000)
    for month in ("2025-02", "2025-03", "2025-04"):
        desk.close(month)

    def ages(month: str) -> tuple[int, int]:
        aging = receivables_aging(desk.association_id, desk.period(month).first_day)
        assert aging is not None
        totals = aging["totals"]
        return totals["days_61_90_cents"], totals["days_over_90_cents"]

    def behind(month: str) -> tuple[str, str]:
        sheet = values(data_sheet(desk.association_id, home_102, desk.period(month)))
        return sheet["units_over_60_days"], sheet["owed_over_60_days"]

    # On 2025-03-31 the January charge is 89 days old and the February
    # one 58: one home is over 60 days, and none over 90.
    assert ages("2025-03") == (30_000, 0)
    assert behind("2025-03") == ("1", "300.00")
    # On 2025-04-30 the January charge is 119 days old and the February
    # one 88: a home over 90 days and a home of 61 to 90 are both over 60.
    assert ages("2025-04") == (31_000, 30_000)
    assert behind("2025-04") == ("2", "610.00")
    # With the February charge paid, the one home left is the one over 90.
    executed(
        "record_owner_payment",
        {
            "unit_id": str(home_101),
            "received_date": "2025-05-02",
            "amount_cents": 31_000,
            "method": "check",
            "reference": "Desk check 9",
        },
        desk.admin,
    )
    desk.close("2025-05")
    assert ages("2025-05") == (0, 30_000)
    assert behind("2025-05") == ("1", "300.00")


@pytest.mark.django_db
def test_a_record_that_ends_on_the_day_is_over_on_the_day(desk: Desk) -> None:
    """An owner whose record ends on the month's last day does not count
    and one whose record starts on it does; the same for a resident; and
    one that starts the day after does not count yet."""
    home_101, home_102, home_103 = desk.unit_ids
    owner_1, tenant_2, owner_3 = desk.person_ids

    def january() -> tuple[str, str, str, str]:
        sheet = values(data_sheet(desk.association_id, home_101, desk.period()))
        return (
            sheet["units_owner_occupied"],
            sheet["units_rented"],
            sheet["units_vacant"],
            sheet["largest_owner_units"],
        )

    # As the desk is built: 101 lived in by its owner, who also owns 102,
    # which is let, and 103 with nobody in it.
    assert january() == ("1", "1", "1", "2")
    # The day after the month's last day changes nothing yet.
    occupy(desk, "set_residency", home_103, [owner_3], "2025-02-01")
    assert january() == ("1", "1", "1", "2")

    other = build_desk(desk.world)
    # On the day itself. 102 is sold to its tenant: the old owner's record
    # ends on the day and is over, and the new owner, whose record starts
    # on the day, lives there.
    occupy(
        other, "set_ownership", other.unit_ids[1], [other.person_ids[1]], "2025-01-31"
    )
    sheet = values(data_sheet(other.association_id, other.unit_ids[0], other.period()))
    assert (
        sheet["units_owner_occupied"],
        sheet["units_rented"],
        sheet["units_vacant"],
        sheet["largest_owner_units"],
    ) == ("2", "0", "1", "1")
    # The resident of 101 leaves on the day, and so lives there no more;
    # the owner of 103 moves in on the day.
    occupy(other, "set_residency", other.unit_ids[0], [], "2025-01-31")
    occupy(
        other, "set_residency", other.unit_ids[2], [other.person_ids[2]], "2025-01-31"
    )
    sheet = values(data_sheet(other.association_id, other.unit_ids[0], other.period()))
    assert (
        sheet["units_owner_occupied"],
        sheet["units_rented"],
        sheet["units_vacant"],
    ) == ("2", "0", "1")
    assert home_102 != other.unit_ids[1] and owner_1 != tenant_2


def bare_books(desk: Desk, unit_label: str = "1") -> tuple[Books, UUID]:
    """An association with a ledger, one home and nothing else."""
    books = new_books(desk.admin)
    unit_id = executed(
        "create_unit",
        {
            "association_id": str(books.association_id),
            "label": unit_label,
            "street": "1 Bare Way",
            "city": "Springfield",
            "postal_code": "00000",
        },
        desk.admin,
    )["unit_id"]
    return books, UUID(unit_id)


def january_of(books: Books) -> Period:
    return Period.objects.get(
        association_id=books.association_id, first_day="2025-01-01"
    )


@pytest.mark.django_db
def test_figures_that_are_left_out(desk: Desk) -> None:
    """A month with no budget has no budget figure, a budget of zero
    assessments no share, and a home with no charge no charge figure. An
    association with no owner, no resident and no entry has zeros."""
    # No budget, no owner, no resident, no charge.
    bare, unit_id = bare_books(desk)
    sheet = data_sheet(bare.association_id, unit_id, january_of(bare))
    assert [figure.name for figure in sheet] == [
        name
        for name, _, _ in TABLE
        if name not in BUDGET_FIGURES and name not in CHARGE_FIGURES
    ]
    assert values(sheet) == {
        "as_of_date": "2025-01-31",
        "association_kind": "hoa",
        "units_total": "1",
        "units_owner_occupied": "0",
        "units_rented": "0",
        "units_vacant": "1",
        # No unit has an owner.
        "largest_owner_units": "0",
        "operating_cash": "0.00",
        "reserve_cash": "0.00",
        "reserve_fund_balance": "0.00",
        "owners_owed": "0.00",
        "units_owing": "0",
        "units_over_60_days": "0",
        "owed_over_60_days": "0.00",
        "unit_owed": "0.00",
        "unit_paid_ahead": "0.00",
        "special_charges_12_months": "0.00",
    }

    # A budget that plans no assessment: the two amounts are zero and the
    # share, which would divide by them, is left out.
    executed(
        "adopt_budget",
        {
            "association_id": str(bare.association_id),
            "first_month": "2025-01",
            "adopted_on": "2025-01-01",
            "lines": [
                {
                    "account_id": bare.account_id("expense_landscaping"),
                    "monthly_cents": [1_000] * 12,
                }
            ],
        },
        desk.admin,
    )
    planned = values(data_sheet(bare.association_id, unit_id, january_of(bare)))
    assert (
        planned["budget_annual_assessments"],
        planned["budget_annual_reserve"],
    ) == ("0.00", "0.00")
    assert "budget_reserve_share_percent" not in planned

    # A budget of reserve assessments alone: the share is all of it.
    reserve_only, home = bare_books(desk)
    executed(
        "adopt_budget",
        {
            "association_id": str(reserve_only.association_id),
            "first_month": "2025-01",
            "adopted_on": "2025-01-01",
            "lines": [
                {
                    "account_id": reserve_only.account_id("reserve_assessment_revenue"),
                    "monthly_cents": [100] * 11 + [101],
                }
            ],
        },
        desk.admin,
    )
    all_reserve = values(
        data_sheet(reserve_only.association_id, home, january_of(reserve_only))
    )
    assert (
        all_reserve["budget_annual_assessments"],
        all_reserve["budget_annual_reserve"],
        all_reserve["budget_reserve_share_percent"],
    ) == ("12.01", "12.01", "100.00")

    # The fixture's second association: its January 2025 belongs to the
    # fiscal year that began in February 2024, which has no budget.
    company = desk.world.company
    closed = Period.objects.get(
        association_id=company.association_ids[1], first_day="2025-01-01"
    )
    fixture = values(
        data_sheet(company.association_ids[1], company.unit_ids[1], closed)
    )
    assert not any(name in fixture for name in BUDGET_FIGURES)
    # Its one entry is 3.00 of interest on the reserve account, and its
    # one home is lived in by its owner.
    assert (
        fixture["reserve_cash"],
        fixture["reserve_fund_balance"],
        fixture["units_owner_occupied"],
        fixture["largest_owner_units"],
        fixture["association_kind"],
    ) == ("3.00", "3.00", "1", "1", "condo")


@pytest.mark.django_db
def test_the_latest_charge_is_the_last_due_by_the_day(world: World) -> None:
    """A home's latest assessment is its charge with the latest due date on
    or before the month's last day, the last created of several due that
    day. A charge due after the day is not it."""
    # January is left open here, so that charges can still be dated in it.
    desk = build_desk(world, close_january=False)
    home = desk.unit_ids[0]

    def latest() -> tuple[str, str]:
        sheet = values(data_sheet(desk.association_id, home, desk.period()))
        return sheet["unit_latest_charge"], sheet["unit_latest_charge_period"]

    assert latest() == ("300.00", "2025-01")
    # Due after the day: it is in the books, and it is not the latest yet.
    bill(desk, home, "2025-02", "2025-02-01", 41_000, 0)
    assert latest() == ("300.00", "2025-01")
    # Due on the day itself.
    bill(desk, home, "2025-Q1", "2025-01-31", 52_000, 0)
    assert latest() == ("520.00", "2025-Q1")
    # A second one due that day: the last created.
    bill(desk, home, "2025", "2025-01-31", 63_000, 0)
    assert latest() == ("630.00", "2025")
    # An earlier due date, created last of all, is not.
    bill(desk, home, "2025-Q2", "2025-01-15", 74_000, 0)
    assert latest() == ("630.00", "2025")
    # Another home's charge is not this home's.
    other = values(data_sheet(desk.association_id, desk.unit_ids[1], desk.period()))
    assert other["unit_latest_charge_period"] == "2025-01"


def test_the_sheets_table_is_the_specs_and_the_worlds() -> None:
    """The product's table of figures has the spec's 22 names, texts and
    marks, in its order, and the golden set's own copy of the names and the
    marks agrees with it."""
    assert list(datasheet.FIGURES) == TABLE
    assert len(datasheet.FIGURE_NAMES) == len(set(datasheet.FIGURE_NAMES)) == 22
    assert len(set(datasheet.FIGURE_TEXTS.values())) == 22
    assert list(questions.FIGURES) == [(name, confirm) for name, _, confirm in TABLE]
    assert datasheet.TO_BE_CONFIRMED == set(questions.TO_BE_CONFIRMED)
    assert datasheet.TO_BE_CONFIRMED == {
        "units_owner_occupied",
        "units_rented",
        "units_vacant",
        "largest_owner_units",
        "special_charges_12_months",
    }


def test_the_special_charges_are_of_the_twelve_months_to_the_day() -> None:
    """The special charges are those due in the twelve months that end on
    the month's last day: the first of them starts eleven months before
    the month does. No charge of a kind other than an assessment can exist
    in this version, so the figure is always 0.00 and the window is what
    can be checked."""
    first_day = datasheet._twelve_months_to
    assert first_day(datetime.date(2025, 6, 1)) == datetime.date(2024, 7, 1)
    assert first_day(datetime.date(2025, 1, 1)) == datetime.date(2024, 2, 1)
    assert first_day(datetime.date(2025, 11, 1)) == datetime.date(2024, 12, 1)
    assert first_day(datetime.date(2025, 12, 1)) == datetime.date(2025, 1, 1)


def test_amounts_and_shares_are_written_without_floats() -> None:
    """An amount is dollars with a point, two decimals and no separator,
    and a share is hundredths of a percent with two decimals."""
    assert dollars(109_000_000) == "1090000.00"
    assert dollars(0) == "0.00"
    assert dollars(5) == "0.05"
    assert dollars(-1_234_567) == "-12345.67"
    assert hundredths(2500) == "25.00"
    assert hundredths(1666) == "16.66"
    assert hundredths(7) == "0.07"
    assert hundredths(10_000) == "100.00"
    # The golden set's module writes them the same way.
    for cents in (0, 5, 99, 100, 109_000_000, -1_234_567):
        assert questions.dollars(cents) == dollars(cents)
    assert questions.hundredths(1666) == hundredths(1666)
