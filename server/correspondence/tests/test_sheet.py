"""The home's sheet (criterion 8 of docs/specs/m4-2-1-owner-emails.md):
`home_sheet` gives six figures of one home for its owner, each with its
name, its text and its value written out here, and its `owed` is the
balance the portal's reading gives the same home and day. Every test here
is rolled back.

The sheet reads no clock: every test hands it a day, a fixed one of the
past but for the one test that holds the sheet to the portal's own
endpoint, which reads the database's date. Charges and payments are written
through the ledger's own commands, `bill_assessment` and
`record_owner_payment`. Every name and every address here is made up.
"""

import datetime
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import World
from agents.report_sheet import cents_of
from conftest import PASSWORD, ApiClient, TwoCompanies, executed
from correspondence.sender import sender_of
from correspondence.sheet import ACTIVITY_PAGE, Figure, dollars, home_sheet
from ledger.tests.books import new_association, new_books, set_up_payload
from ledger.tests.documents import bill, day, pay
from portal.balances import unit_activity, unit_figures
from portal.tests.support import (
    LONG_AGO,
    new_owner,
    new_person,
    read_today,
    set_owners,
    signed_in,
    signed_up,
)
from tenancy.context import set_company

# The first day of an owner who has owned a home for longer than its books
# go back.
SINCE = day(LONG_AGO)
# A day after everything a test dates in 2025.
END_OF_2025 = day("2025-12-31")


def _figures(
    owed: str,
    paid_ahead: str,
    latest_payment: str,
    latest_payment_day: str,
    latest_charge: str,
    latest_charge_day: str,
) -> list[Figure]:
    """A sheet as a test writes it out: the six names and their texts, in
    the sheet's order, each with the value the test states."""
    return [
        Figure(name="owed", text="Amount owed", value=owed),
        Figure(name="paid_ahead", text="Amount paid ahead", value=paid_ahead),
        Figure(
            name="latest_payment", text="Latest payment received", value=latest_payment
        ),
        Figure(
            name="latest_payment_day",
            text="Day of the latest payment",
            value=latest_payment_day,
        ),
        Figure(name="latest_charge", text="Latest charge", value=latest_charge),
        Figure(
            name="latest_charge_day",
            text="Day the latest charge was due",
            value=latest_charge_day,
        ),
    ]


def _sheet(
    unit_id: UUID, owned_since: datetime.date | None, as_of: datetime.date
) -> list[Figure]:
    """The sheet of a home whose association has books."""
    sheet = home_sheet(unit_id, owned_since, as_of)
    assert sheet is not None
    return sheet


def _balance_of(sheet: list[Figure]) -> int:
    """The signed balance a sheet states, in cents: what is owed, less what
    is paid ahead. A sheet never states both."""
    values = {figure.name: figure.value for figure in sheet}
    owed = cents_of(values["owed"].removeprefix("$"))
    paid_ahead = cents_of(values["paid_ahead"].removeprefix("$"))
    assert owed >= 0 and paid_ahead >= 0 and 0 in (owed, paid_ahead), values
    return owed - paid_ahead


def _in_words(a_day: datetime.date) -> str:
    """A day as a sheet writes it, written here apart from the product's
    own function: for the one test whose day is the database's."""
    return f"{a_day:%B} {a_day.day}, {a_day.year}"


def _statements(captured: CaptureQueriesContext) -> list[str]:
    return [query["sql"] for query in captured.captured_queries]


# --- The six figures --------------------------------------------------------------


@pytest.mark.django_db
def test_the_sheet_of_a_home_that_owes(world: World) -> None:
    """protects=criterion 8 for a home that owes: the six figures, each
    with its name, its text and its value, an amount as `$1,234.56` and a
    day as `February 10, 2025`, from one statement for the balance and one
    for a page of the home's charges and payments;
    fails_when=what is owed is stated as paid ahead, a figure's name or
    text is another, an amount or a day is written another way, the
    charge's day stands for the payment's, or the sheet sends a statement
    more;
    no_claim=one charge and one payment; the day is handed in.
    """
    admin = world.admin
    unit_id = world.fresh_unit(new_books(admin).association_id)
    bill(admin, unit_id, "2025-02", "2025-02-01", 150_000)
    pay(admin, unit_id, "2025-02-10", 26_544)

    with CaptureQueriesContext(connection) as captured:
        sheet = home_sheet(unit_id, SINCE, day("2025-02-28"))

    assert sheet == _figures(
        owed="$1,234.56",
        paid_ahead="$0.00",
        latest_payment="$265.44",
        latest_payment_day="February 10, 2025",
        latest_charge="$1,500.00",
        latest_charge_day="February 1, 2025",
    )
    assert len(captured.captured_queries) == 2, _statements(captured)


@pytest.mark.django_db
def test_the_sheet_of_the_fixtures_home_which_is_paid_ahead(world: World) -> None:
    """protects=criterion 8 for a home that is paid ahead: the fixture's
    home 101, billed 30,000 cents due 2025-01-01 and paid 45,000 on
    2025-01-10, owes nothing and is 150 dollars ahead;
    fails_when=the credit is stated as owed, or as a negative amount owed,
    or the payment's amount or day is the charge's;
    no_claim=the fixture's rows, read as of a fixed day after them.
    """
    assert home_sheet(world.company.unit_ids[0], SINCE, END_OF_2025) == _figures(
        owed="$0.00",
        paid_ahead="$150.00",
        latest_payment="$450.00",
        latest_payment_day="January 10, 2025",
        latest_charge="$300.00",
        latest_charge_day="January 1, 2025",
    )


@pytest.mark.django_db
def test_the_sheet_of_a_home_with_no_payment(world: World) -> None:
    """protects=criterion 8 for a home with no payment: both payment
    figures are "none", and a home with books and nothing billed states
    "none" four times and two amounts of nothing;
    fails_when=a figure with nothing behind it is empty, a zero amount, a
    day, or missing from the sheet;
    no_claim=a home with a payment and no charge is held by the test of
    the owner's first day.
    """
    admin = world.admin
    association_id = new_books(admin).association_id
    billed = world.fresh_unit(association_id)
    untouched = world.fresh_unit(association_id)
    bill(admin, billed, "2025-03", "2025-03-01", 30_000)

    assert home_sheet(billed, SINCE, END_OF_2025) == _figures(
        owed="$300.00",
        paid_ahead="$0.00",
        latest_payment="none",
        latest_payment_day="none",
        latest_charge="$300.00",
        latest_charge_day="March 1, 2025",
    )
    assert home_sheet(untouched, SINCE, END_OF_2025) == _figures(
        owed="$0.00",
        paid_ahead="$0.00",
        latest_payment="none",
        latest_payment_day="none",
        latest_charge="none",
        latest_charge_day="none",
    )


@pytest.mark.django_db
def test_the_latest_charge_is_found_behind_more_payments_than_a_page(
    world: World,
) -> None:
    """protects=criterion 8 for a home with more payments after its newest
    charge than a page of `unit_activity` holds: the sheet asks for the
    next page until it holds one item of each kind, and stops there;
    fails_when=the sheet reads one page, or two, and states "none" for a
    charge that stands on the third; states the oldest charge or the
    oldest payment for the newest; or goes on asking after it holds both;
    no_claim=the page is the sheet's own `ACTIVITY_PAGE`, read here; the
    list's order is the portal's.
    """
    admin = world.admin
    unit_id = world.fresh_unit(new_books(admin).association_id)
    # More payments than two pages hold, each of one dollar, all received
    # after the newest charge fell due. An older charge of exactly their
    # sum stands behind it, so that the figures below do not move with the
    # page's size.
    behind = 2 * ACTIVITY_PAGE + 1
    bill(admin, unit_id, "2025-01", "2025-01-01", 100 * behind)
    bill(admin, unit_id, "2025-Q1", "2025-01-02", 150_000)
    for _ in range(behind):
        pay(admin, unit_id, "2025-01-03", 100)
    pay(admin, unit_id, "2025-03-15", 26_544)

    # What the test rests on: the first two pages hold payments alone.
    after = None
    for _ in range(2):
        page, after = unit_activity(unit_id, SINCE, END_OF_2025, after, ACTIVITY_PAGE)
        assert {item.kind for item in page} == {"payment"}
        assert len(page) == ACTIVITY_PAGE and after is not None

    with CaptureQueriesContext(connection) as captured:
        sheet = home_sheet(unit_id, SINCE, END_OF_2025)

    assert sheet == _figures(
        owed="$1,234.56",
        paid_ahead="$0.00",
        latest_payment="$265.44",
        latest_payment_day="March 15, 2025",
        latest_charge="$1,500.00",
        latest_charge_day="January 2, 2025",
    )
    # The balance, and three pages.
    assert len(captured.captured_queries) == 4, _statements(captured)

    # A newer charge: both kinds now stand on the first page, and the
    # sheet asks for no second one, though the list goes on.
    bill(admin, unit_id, "2025-04", "2025-04-01", 30_000)
    with CaptureQueriesContext(connection) as captured:
        sheet = home_sheet(unit_id, SINCE, END_OF_2025)
    assert sheet == _figures(
        owed="$1,534.56",
        paid_ahead="$0.00",
        latest_payment="$265.44",
        latest_payment_day="March 15, 2025",
        latest_charge="$300.00",
        latest_charge_day="April 1, 2025",
    )
    assert len(captured.captured_queries) == 2, _statements(captured)


@pytest.mark.django_db
def test_the_latest_payment_is_found_behind_more_charges_than_a_page(
    world: World,
) -> None:
    """protects=criterion 8 for a home with more charges after its newest
    payment than a page of `unit_activity` holds: the payment is still
    found, on a later page;
    fails_when=the sheet reads one page, or two, and states "none" for a
    payment that stands on the third, or states the oldest payment or the
    oldest charge for the newest;
    no_claim=the charges that fill the pages are labelled with months far
    in the future, since a home has one charge for a label; nothing reads
    a label here.
    """
    admin = world.admin
    unit_id = world.fresh_unit(new_books(admin).association_id)
    # More charges than two pages hold, each of one dollar, all due after
    # the newest payment was received. An older payment of exactly their
    # sum stands behind it, so that the figures below do not move with the
    # page's size.
    behind = 2 * ACTIVITY_PAGE + 1
    pay(admin, unit_id, "2025-01-01", 100 * behind)
    pay(admin, unit_id, "2025-01-02", 26_544)
    for number in range(behind):
        label = f"{2030 + number // 12}-{number % 12 + 1:02d}"
        bill(admin, unit_id, label, "2025-01-03", 100)
    bill(admin, unit_id, "2025-03", "2025-03-01", 150_000)

    # What the test rests on: the first two pages hold charges alone.
    after = None
    for _ in range(2):
        page, after = unit_activity(unit_id, SINCE, END_OF_2025, after, ACTIVITY_PAGE)
        assert {item.kind for item in page} == {"charge"}
        assert len(page) == ACTIVITY_PAGE and after is not None

    with CaptureQueriesContext(connection) as captured:
        sheet = home_sheet(unit_id, SINCE, END_OF_2025)

    assert sheet == _figures(
        owed="$1,234.56",
        paid_ahead="$0.00",
        latest_payment="$265.44",
        latest_payment_day="January 2, 2025",
        latest_charge="$1,500.00",
        latest_charge_day="March 1, 2025",
    )
    assert len(captured.captured_queries) == 4, _statements(captured)


@pytest.mark.django_db
def test_a_home_of_an_association_with_no_books_has_no_sheet(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=criterion 8 for an association with no books: the sheet is
    None, so that no figure is offered for such a home; and a home the
    company cannot see has no sheet either;
    fails_when=six figures of nothing are given for a home whose
    association has no ledger, for another company's home, or for an id
    that is no home;
    no_claim=the other company's home has a sheet inside its own company,
    which the last lines show.
    """
    admin = world.admin
    no_books = world.fresh_unit(new_association(admin))
    theirs = two_companies.b.unit_ids[0]

    assert home_sheet(no_books, SINCE, END_OF_2025) is None
    assert home_sheet(theirs, SINCE, END_OF_2025) is None
    assert home_sheet(uuid4(), SINCE, END_OF_2025) is None

    set_company(two_companies.b.id)
    assert _balance_of(_sheet(theirs, SINCE, END_OF_2025)) == -15_000
    set_company(world.company.id)


@pytest.mark.django_db
def test_an_amount_is_written_with_a_dollar_sign_commas_and_two_decimals() -> None:
    """protects=a figure's amount is `$` and then the report sheet's own
    writing of the cents, so that a letter and a page read `$1,234.56`;
    fails_when=`dollars` leaves the sign or the commas out, writes cents
    as dollars, or drops a zero of the cents;
    no_claim=`amount` of `agents/report_sheet.py` has its own tests; a
    sheet states no negative amount.
    """
    assert [dollars(cents) for cents in (0, 5, 50, 123_456, 100_000_000)] == [
        "$0.00",
        "$0.05",
        "$0.50",
        "$1,234.56",
        "$1,000,000.00",
    ]


# --- The day, and the owner's first day ------------------------------------------------


@pytest.mark.django_db
def test_the_sheet_is_of_the_day_it_is_handed_and_reads_no_clock(
    world: World,
) -> None:
    """protects=nothing dated after `as_of` is counted or stated, and the
    sheet reads no clock: handed a day of the past, with nothing patched,
    it gives that day's figures;
    fails_when=a charge or a payment dated after the day is the latest one
    or is in the balance, the sheet states today's figures whatever day it
    is handed, or one of its statements asks the database for its date or
    its time;
    no_claim=every caller of the piece hands in the database's date,
    which the commands' and the readings' tests hold.
    """
    admin = world.admin
    unit_id = world.fresh_unit(new_books(admin).association_id)
    bill(admin, unit_id, "2025-02", "2025-02-01", 150_000)
    pay(admin, unit_id, "2025-02-10", 26_544)
    bill(admin, unit_id, "2025-03", "2025-03-01", 30_000)
    pay(admin, unit_id, "2025-03-10", 40_000)

    with CaptureQueriesContext(connection) as captured:
        by_day = {
            as_of: home_sheet(unit_id, SINCE, day(as_of))
            for as_of in (
                "2025-01-31",
                "2025-02-01",
                "2025-02-09",
                "2025-02-10",
                "2025-02-28",
                "2025-03-01",
                "2025-03-10",
            )
        }

    nothing = _figures("$0.00", "$0.00", "none", "none", "none", "none")
    billed = _figures(
        "$1,500.00", "$0.00", "none", "none", "$1,500.00", "February 1, 2025"
    )
    paid = _figures(
        "$1,234.56",
        "$0.00",
        "$265.44",
        "February 10, 2025",
        "$1,500.00",
        "February 1, 2025",
    )
    assert by_day == {
        "2025-01-31": nothing,
        "2025-02-01": billed,
        "2025-02-09": billed,
        "2025-02-10": paid,
        "2025-02-28": paid,
        "2025-03-01": _figures(
            "$1,534.56",
            "$0.00",
            "$265.44",
            "February 10, 2025",
            "$300.00",
            "March 1, 2025",
        ),
        "2025-03-10": _figures(
            "$1,134.56",
            "$0.00",
            "$400.00",
            "March 10, 2025",
            "$300.00",
            "March 1, 2025",
        ),
    }
    for statement in _statements(captured):
        lowered = statement.lower()
        assert "current_date" not in lowered, statement
        assert "now()" not in lowered and "current_timestamp" not in lowered, statement


@pytest.mark.django_db
def test_nothing_from_before_the_owners_first_day_is_a_latest_figure(
    world: World,
) -> None:
    """protects=portal rule 5 for the sheet: a charge or a payment dated
    before the owner's first day is not that owner's latest charge or
    payment, so that a reply states no earlier owner's payment; the first
    day itself counts;
    fails_when=the sheet lists the home's charges and payments without the
    owner's first day and states the earlier owner's payment or charge, or
    leaves out what is dated on the first day;
    no_claim=the amount owed is the home's balance whoever owned it, as
    the portal states it; the first day is the one the sender's rule gives
    the new owner.
    """
    admin = world.admin
    unit_id = world.fresh_unit(new_books(admin).association_id)
    earlier = new_person(admin, "earlier.owner@example.com", "Ermintrude Sheet-Test")
    later = new_person(admin, "later.owner@example.com", "Lysander Sheet-Test")
    set_owners(admin, unit_id, [earlier])
    bill(admin, unit_id, "2025-01", "2025-01-01", 30_000)
    pay(admin, unit_id, "2025-01-10", 45_000)
    set_owners(admin, unit_id, [later], "2025-02-01")
    (home,) = sender_of("later.owner@example.com").homes
    assert (home.unit_id, home.owned_since) == (unit_id, day("2025-02-01"))

    # The new owner: the home's credit, and no charge or payment of theirs.
    assert home_sheet(unit_id, home.owned_since, END_OF_2025) == _figures(
        owed="$0.00",
        paid_ahead="$150.00",
        latest_payment="none",
        latest_payment_day="none",
        latest_charge="none",
        latest_charge_day="none",
    )
    # A first day on the day of the payment: the payment counts, and the
    # charge of nine days before does not. A day later, neither does.
    assert home_sheet(unit_id, day("2025-01-10"), END_OF_2025) == _figures(
        owed="$0.00",
        paid_ahead="$150.00",
        latest_payment="$450.00",
        latest_payment_day="January 10, 2025",
        latest_charge="none",
        latest_charge_day="none",
    )
    assert home_sheet(unit_id, day("2025-01-11"), END_OF_2025) == _figures(
        owed="$0.00",
        paid_ahead="$150.00",
        latest_payment="none",
        latest_payment_day="none",
        latest_charge="none",
        latest_charge_day="none",
    )
    # What the new owner is billed and pays is theirs.
    bill(admin, unit_id, "2025-03", "2025-03-01", 30_000)
    pay(admin, unit_id, "2025-03-05", 20_000)
    assert home_sheet(unit_id, home.owned_since, END_OF_2025) == _figures(
        owed="$0.00",
        paid_ahead="$50.00",
        latest_payment="$200.00",
        latest_payment_day="March 5, 2025",
        latest_charge="$300.00",
        latest_charge_day="March 1, 2025",
    )


# --- One balance of one home at one moment ------------------------------------------------


@pytest.mark.django_db
def test_the_sheet_states_the_balance_the_portals_function_gives(
    world: World,
) -> None:
    """protects=criterion 8's last clause: what a sheet states as owed or
    as paid ahead is the balance `unit_figures` of the portal gives the
    same home, first day and day, so that a reply and the portal never
    state two balances of one home at one moment;
    fails_when=the sheet's balance differs from the portal's for a home
    that owes, one that is ahead or one that is settled, on any of the
    days asked, or states an amount both as owed and as paid ahead;
    no_claim=the function the portal's endpoint calls, asked directly; the
    endpoint itself is the next test's.
    """
    admin = world.admin
    association_id = new_books(admin).association_id
    owes, ahead, settled = (world.fresh_unit(association_id) for _ in range(3))
    for unit_id in (owes, ahead, settled):
        bill(admin, unit_id, "2025-01", "2025-01-01", 30_000)
    pay(admin, owes, "2025-01-10", 10_000)
    pay(admin, ahead, "2025-01-05", 60_000)
    pay(admin, settled, "2025-01-31", 30_000)
    homes = (owes, ahead, settled, world.company.unit_ids[0])

    stated = {
        as_of: [_balance_of(_sheet(unit_id, SINCE, day(as_of))) for unit_id in homes]
        for as_of in (
            "2024-12-31",
            "2025-01-04",
            "2025-01-09",
            "2025-01-10",
            "2025-12-31",
        )
    }

    assert stated == {
        as_of: [
            unit_figures(unit_id, SINCE, day(as_of)).balance_cents for unit_id in homes
        ]
        for as_of in stated
    }
    # And written out, so that the two are not wrong together.
    assert stated == {
        "2024-12-31": [0, 0, 0, 0],
        "2025-01-04": [30_000, 30_000, 30_000, 30_000],
        "2025-01-09": [30_000, -30_000, 30_000, 30_000],
        "2025-01-10": [20_000, -30_000, 30_000, -15_000],
        "2025-12-31": [20_000, -30_000, 0, -15_000],
    }


def _portal_units(client: ApiClient) -> tuple[str, dict[str, int]]:
    """What the owner portal shows a signed-in owner: the day its figures
    are of, and each home's balance in cents by the home's id."""
    response = client.get("/api/portal/units")
    assert response.status_code == 200, response.content
    body = response.json()
    return body["as_of"], {
        item["unit"]["id"]: item["balance_cents"] for item in body["items"]
    }


@pytest.mark.django_db
def test_the_sheet_states_the_balance_the_portal_shows_the_owner(
    world: World,
) -> None:
    """protects=criterion 8's last clause at the portal's own endpoint: an
    owner with a login reads a balance in the portal, and the sheet of the
    same home, for the first day the sender's rule gives that owner and the
    day the portal says its figures are of, states that balance: for a
    home that owes, with a charge and a payment dated tomorrow that neither
    counts, and for the fixture's home, which is paid ahead;
    fails_when=the sheet and the portal state two balances of one home on
    one day, the sheet counts or states what is dated after the portal's
    day, or the sheet's latest charge is not the newest item the owner's
    own activity lists;
    no_claim=the portal's day is the database's date, a day of UTC, which
    the endpoint reads and this test hands on; no clock is set.
    """
    admin = world.admin
    today = read_today()
    this_month = today.iso[:7]
    association_id = new_association(admin)
    executed("set_up_ledger", set_up_payload(association_id, this_month), admin)
    owner = new_owner(world, "portal.owner@example.com", association_id)
    bill(admin, owner.unit_id, this_month, today.iso, 123_456)
    bill(admin, owner.unit_id, this_month[:4], today.plus(1), 5_000)
    pay(admin, owner.unit_id, today.plus(1), 700)

    client = signed_up(world, owner)
    as_of, balances = _portal_units(client)
    activity = client.get(f"/api/portal/units/{owner.unit_id}/activity").json()
    assert as_of == today.iso
    assert balances == {str(owner.unit_id): 123_456}
    assert activity["items"] == [
        {
            "date": today.iso,
            "kind": "charge",
            "description": f"Assessment {this_month}",
            "amount_cents": 123_456,
        }
    ]

    set_company(world.company.id)
    (home,) = sender_of("portal.owner@example.com").homes
    assert (home.unit_id, home.owned_since) == (owner.unit_id, SINCE)
    sheet = _sheet(owner.unit_id, home.owned_since, day(as_of))
    assert sheet == _figures(
        owed="$1,234.56",
        paid_ahead="$0.00",
        latest_payment="none",
        latest_payment_day="none",
        latest_charge="$1,234.56",
        latest_charge_day=_in_words(today.date),
    )
    assert _balance_of(sheet) == balances[str(owner.unit_id)]
    # Handed tomorrow's date, the sheet says what the portal will say then.
    tomorrow = _sheet(owner.unit_id, home.owned_since, day(today.plus(1)))
    assert _balance_of(tomorrow) == 123_456 + 5_000 - 700
    assert {figure.name: figure.value for figure in tomorrow}["latest_payment"] == (
        "$7.00"
    )

    # The fixture's owner, whose home is 150 dollars ahead.
    company = world.company
    as_of, balances = _portal_units(
        signed_in(company.id, company.owner_email, PASSWORD)
    )
    assert balances == {str(company.unit_ids[0]): -15_000}
    set_company(company.id)
    (home,) = sender_of(company.owner_email).homes
    assert (home.unit_id, home.owned_since) == (company.unit_ids[0], SINCE)
    sheet = _sheet(home.unit_id, home.owned_since, day(as_of))
    assert sheet == _figures(
        owed="$0.00",
        paid_ahead="$150.00",
        latest_payment="$450.00",
        latest_payment_day="January 10, 2025",
        latest_charge="$300.00",
        latest_charge_day="January 1, 2025",
    )
    assert _balance_of(sheet) == balances[str(company.unit_ids[0])]
