"""The home's sheet of an email,
`GET /api/owner-emails/{email_id}/home-sheet?unit_id=` (the third reading
of docs/specs/m4-2-1-owner-emails.md, and the last words of its criterion
4): the six figures of a home the sender owns today, as of the database's
date, the two codes it refuses with, and what it does not find or take.

The fixture's first home, `101`, was billed 30,000 cents due 2025-01-01
and paid 45,000 cents on 2025-01-10, and is owned since 2024-01-01 by the
person whose record holds the fixture's owner's address. Every test is
rolled back, and none sets a clock: an ownership that ended ended on a
day far in the past.
"""

import datetime
from uuid import UUID, uuid4

import pytest

from actions.tests.world import World
from conftest import ApiClient, TwoCompanies, executed
from correspondence.sheet import home_sheet
from correspondence.tests.readings_support import (
    LIST,
    MISSING,
    NOT_FOUND,
    a_home,
    a_person,
    an_association,
    home_sheet_of,
    sold,
    their_email,
)
from correspondence.tests.support import database_day, receive, set_aside

NOT_THE_SENDERS_HOME = {"error_code": "not_the_senders_home"}
NO_BOOKS = {"error_code": "no_books"}
# The fixture's owner's first day in the first home.
OWNED_SINCE = datetime.date(2024, 1, 1)


@pytest.mark.django_db
def test_the_sheet_gives_the_six_figures_of_a_home_the_sender_owns_today(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=the third reading and owner email rule 4: for a home the
    sender owns today whose association has books the sheet answers 200
    with the home, its label, the database's date and the six figures,
    which are `home_sheet`'s for that home, that owner's first day and
    that day;
    fails_when=the answer holds another name than the four, or a figure
    another than its three; a figure's name, text or value is not the one
    written out here, in the sheet's order; `as_of` is not the database's
    date; the figures are not what `home_sheet` gives for the home, the
    owner's first day and the database's date; or the sheet is not given
    for an email that is finished, whose figures a person may still read;
    no_claim=the fixture's home, 15,000 cents ahead, asked for an email
    written with a name and in capitals; what the six figures are for
    other homes is the test of the sheet's own.
    """
    company = world.company
    manager = world.actors["manager"]
    home = company.unit_ids[0]
    email_id = receive(manager, f"A Made-up Sender <{company.owner_email.upper()}>")
    today = database_day()

    response = home_sheet_of(clients["read_only"], email_id, home)

    assert response.status_code == 200, response.content
    assert response.json() == {
        "unit_id": str(home),
        "unit_label": "101",
        "as_of": today.isoformat(),
        "figures": [
            {"name": "owed", "text": "Amount owed", "value": "$0.00"},
            {"name": "paid_ahead", "text": "Amount paid ahead", "value": "$150.00"},
            {
                "name": "latest_payment",
                "text": "Latest payment received",
                "value": "$450.00",
            },
            {
                "name": "latest_payment_day",
                "text": "Day of the latest payment",
                "value": "January 10, 2025",
            },
            {"name": "latest_charge", "text": "Latest charge", "value": "$300.00"},
            {
                "name": "latest_charge_day",
                "text": "Day the latest charge was due",
                "value": "January 1, 2025",
            },
        ],
    }
    # The function's own, for the same home, first day and day.
    figures = home_sheet(home, OWNED_SINCE, today)
    assert figures is not None
    assert response.json()["figures"] == [
        {"name": found.name, "text": found.text, "value": found.value}
        for found in figures
    ]
    # A finished email's home is still read.
    assert set_aside(manager, email_id).outcome == "executed"
    again = home_sheet_of(clients["manager"], email_id, home)
    assert (again.status_code, again.json()) == (200, response.json())


@pytest.mark.django_db
def test_the_sheet_is_of_the_senders_own_first_day_in_the_home(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=the third reading, owner email rule 4 and portal rule 5:
    the figures are `home_sheet`'s for the first day of the sender's own
    unbroken ownership, so a letter states what the portal shows that
    owner, and no charge or payment of the owner before;
    fails_when=for an owner whose first day is after the home's one
    charge the sheet states that charge, as when the sheet is asked with
    no first day or with another owner's; the figures are not what
    `home_sheet` gives for the home, that first day and the database's
    date; or the owner before, who sold, is still read the home's sheet;
    no_claim=the fixture's home passes to a person with an address on
    2025-01-05, after its charge was due on 2025-01-01 and before its
    payment of 2025-01-10: days far in the past, and no clock is set.
    """
    company = world.company
    manager = world.actors["manager"]
    home = company.unit_ids[0]
    buyer = a_person(world, "A Made-up Buyer", "buyer@example.com")
    executed(
        "set_ownership",
        {"unit_id": str(home), "person_ids": [str(buyer)], "start_date": "2025-01-05"},
        world.admin,
    )
    buyers = receive(manager, "A Made-up Buyer <buyer@example.com>")
    sellers = receive(manager, company.owner_email)
    client = clients["accountant"]
    today = database_day()

    response = home_sheet_of(client, buyers, home)

    assert response.status_code == 200, response.content
    assert {found["name"]: found["value"] for found in response.json()["figures"]} == {
        "owed": "$0.00",
        "paid_ahead": "$150.00",
        "latest_payment": "$450.00",
        "latest_payment_day": "January 10, 2025",
        # The charge was due before the buyer's first day.
        "latest_charge": "none",
        "latest_charge_day": "none",
    }
    since_the_sale = home_sheet(home, datetime.date(2025, 1, 5), today)
    assert since_the_sale is not None
    assert response.json()["figures"] == [
        {"name": found.name, "text": found.text, "value": found.value}
        for found in since_the_sale
    ]
    # With no first day, or the seller's, the sheet would state the charge.
    for first_day in (None, OWNED_SINCE):
        other = home_sheet(home, first_day, today)
        assert other is not None
        assert {found.name: found.value for found in other}["latest_charge"] == (
            "$300.00"
        )
    refused = home_sheet_of(client, sellers, home)
    assert (refused.status_code, refused.json()) == (409, NOT_THE_SENDERS_HOME)


@pytest.mark.django_db
def test_the_sheet_takes_no_day(world: World, clients: dict[str, ApiClient]) -> None:
    """protects=the third reading and owner email rule 4: a figure is of
    the database's own day, and the sheet takes no day from a request;
    fails_when=an `as_of`, an `on` or a `day` in the address changes the
    answer, as when the sheet states what the home owed on a day a page
    chose;
    no_claim=the day sent is 2025-01-05, before the home's payment, on
    which `home_sheet` gives 30,000 cents owed and no payment: the test
    shows the function would answer otherwise, and that the reading does
    not.
    """
    company = world.company
    home = company.unit_ids[0]
    email_id = receive(world.actors["manager"], company.owner_email)
    client = clients["accountant"]
    plain = home_sheet_of(client, email_id, home)
    assert plain.status_code == 200
    assert plain.json()["as_of"] == database_day().isoformat()

    earlier = home_sheet(home, OWNED_SINCE, datetime.date(2025, 1, 5))
    assert earlier is not None
    assert {found.name: found.value for found in earlier} == {
        "owed": "$300.00",
        "paid_ahead": "$0.00",
        "latest_payment": "none",
        "latest_payment_day": "none",
        "latest_charge": "$300.00",
        "latest_charge_day": "January 1, 2025",
    }
    for name in ("as_of", "on", "day"):
        asked = home_sheet_of(client, email_id, home, **{name: "2025-01-05"})
        assert (asked.status_code, asked.json()) == (200, plain.json()), name


@pytest.mark.django_db
def test_the_sheet_is_refused_for_a_home_the_sender_does_not_own_today(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 4's last words and owner email rule 4: no figure
    of a home's account is read out for an email whose sender does not
    own that home today, by the address on the owner's record;
    fails_when=the sheet answers anything but 409 with
    `not_the_senders_home` and nothing else for another owner's home, for
    the fixture's home asked for an email of an address on no record, for
    a home of a person who lives there and owns none, or for the sender's
    own home after the ownership ended; any such answer holds a figure;
    or a home that is neither the sender's nor of an association with
    books answers `no_books` and not the first of the two;
    no_claim=the ownership that ended passed to another person on
    2024-06-01, far in the past; no clock is set. The same email is asked
    before and after.
    """
    company = world.company
    manager = world.actors["manager"]
    client = clients["manager"]
    home = company.unit_ids[0]
    owners = receive(manager, company.owner_email, subject="The owner's")
    nobodys = receive(manager, "nobody-on-record@example.com", subject="Nobody's")
    neighbour = a_person(world, "A Made-up Neighbour", "neighbour@example.com")
    neighbours_home = a_home(world, "102", [neighbour])
    no_books = an_association(world, "A Made-up Association Without Books")
    neighbours_other = a_home(world, "7", [neighbour], no_books)
    # A person who lives in the neighbour's home and owns none.
    tenant = a_person(world, "A Made-up Tenant", "tenant@example.com")
    executed(
        "set_residency",
        {
            "unit_id": str(neighbours_home),
            "person_ids": [str(tenant)],
            "start_date": "2024-03-01",
        },
        world.admin,
    )
    tenants = receive(manager, "tenant@example.com", subject="The tenant's")

    def refused(email_id: UUID, unit_id: UUID) -> None:
        response = home_sheet_of(client, email_id, unit_id)
        assert response.status_code == 409, response.content
        assert response.json() == NOT_THE_SENDERS_HOME

    # The owner's own home is read, and the neighbour's is not.
    assert home_sheet_of(client, owners, home).status_code == 200
    refused(owners, neighbours_home)
    # An address on no record owns no home.
    refused(nobodys, home)
    refused(nobodys, neighbours_home)
    # Living in a home is not owning it.
    refused(tenants, neighbours_home)
    # A home that is not the sender's and has no books: the first of the
    # two codes.
    refused(owners, neighbours_other)
    # An ownership that ended: the home has passed to another person.
    sold(world, home)
    refused(owners, home)
    # And the neighbour, whose record holds another address, reads theirs.
    theirs = receive(manager, "neighbour@example.com", subject="The neighbour's")
    assert home_sheet_of(client, theirs, neighbours_home).status_code == 200
    refused(theirs, home)


@pytest.mark.django_db
def test_the_sheet_is_refused_for_a_home_whose_association_has_no_books(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 4's last words: a home the sender owns today
    whose association has no books has no figures, and the sheet says so
    with the code `finalize_owner_reply` refuses a figure with;
    fails_when=the sheet answers anything but 409 with `no_books` and
    nothing else for such a home, as when it gives six figures of
    nothing; or the same sender's home of an association with books is
    not read;
    no_claim=one more association of the company, made here with no
    ledger, and one home of it the fixture's owner owns since 2024-02-01.
    """
    company = world.company
    email_id = receive(world.actors["manager"], company.owner_email)
    without = an_association(world, "A Made-up Association Without Books")
    bare = a_home(world, "7", [company.person_ids[0]], without)
    client = clients["read_only"]

    response = home_sheet_of(client, email_id, bare)

    assert (response.status_code, response.json()) == (409, NO_BOOKS)
    assert home_sheet(bare, datetime.date(2024, 2, 1), database_day()) is None
    assert home_sheet_of(client, email_id, company.unit_ids[0]).status_code == 200


@pytest.mark.django_db
def test_what_the_sheet_does_not_find_and_what_it_must_be_given(
    world: World, clients: dict[str, ApiClient], two_companies: TwoCompanies
) -> None:
    """protects=the third reading and work rule 7: an email or a home
    that is not the company's answers 404, and a request that names no
    home 422;
    fails_when=the sheet answers anything but 404 with the one body for
    another company's email, for an email that exists nowhere, for
    another company's home or for a home that exists nowhere; a 404
    tells the two apart; a request with no `unit_id`, or with one that is
    no id, or for an email id that is no id, answers anything but 422; or
    another company's home answers 409, which would say the home exists;
    no_claim=company B's fixture home and one email of company B.
    """
    company = world.company
    b = two_companies.b
    ours = receive(world.actors["manager"], company.owner_email)
    theirs = their_email(two_companies)
    home = company.unit_ids[0]
    client = clients["admin"]
    assert home_sheet_of(client, ours, home).status_code == 200

    answers = [
        home_sheet_of(client, email_id, unit_id)
        for email_id, unit_id in (
            (theirs, home),
            (MISSING, home),
            (uuid4(), home),
            (ours, b.unit_ids[0]),
            (ours, MISSING),
            (theirs, b.unit_ids[0]),
        )
    ]
    for answer in answers:
        assert (answer.status_code, answer.json()) == (404, NOT_FOUND)
    assert len({answer.content for answer in answers}) == 1

    assert home_sheet_of(client, ours, None).status_code == 422
    assert home_sheet_of(client, ours, "not-an-id").status_code == 422
    assert home_sheet_of(client, ours, "").status_code == 422
    no_email = client.get(f"{LIST}/not-an-id/home-sheet", {"unit_id": str(home)})
    assert no_email.status_code == 422
    assert client.post(f"{LIST}/{ours}/home-sheet", {}).status_code == 405
