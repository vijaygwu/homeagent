"""Who sent an owner's email (criterion 3 of
docs/specs/m4-2-1-owner-emails.md): `sender_of` gives each of the four
standings, and `senders_of` the same address, the same people, the same
homes, the same standing and the same name for the same sender's line, on
rows written out in each test through the commands a staff member has.
Every test here is rolled back.

No test sets a clock. Today is the database's date, read once in a test
that speaks of it, and every other day is far in the past. Every name and
every address here is made up.
"""

import datetime
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.actor import Actor
from actions.tests.world import World
from conftest import TwoCompanies, executed, staff_actor
from correspondence.sender import (
    Sender,
    SenderHome,
    SenderPerson,
    sender_of,
    senders_of,
)
from ledger.tests.books import new_association
from ledger.tests.documents import day
from portal import ownership
from portal.tests.support import LONG_AGO, new_person, read_today, set_owners
from tenancy.context import set_company
from tenancy.models import Person

# A home as a test writes it out: its id, its label, its association's id
# and name, and the first day of its owner's unbroken ownership.
Home = tuple[UUID, str, UUID, str, datetime.date]


def _home(actor: Actor, association_id: UUID, label: str) -> UUID:
    """A new home of an association, under a label the test chooses."""
    return UUID(
        executed(
            "create_unit",
            {
                "association_id": str(association_id),
                "label": label,
                "street": f"{label} Made-Up Lane",
                "city": "Springfield",
                "postal_code": "00000",
            },
            actor,
        )["unit_id"]
    )


def _hold(
    line: str,
    *,
    address: str,
    standing: str,
    name: str | None,
    people: list[tuple[UUID, str]],
    homes: list[Home],
) -> None:
    """Hold what both functions say of one sender's line to what the test
    wrote out: `sender_of` with each home's first day, and `senders_of`,
    under the line as it was written, with the same address, the same
    people and the same homes in the same order, and no first day."""
    persons = tuple(
        SenderPerson(person_id=person_id, full_name=full_name)
        for person_id, full_name in people
    )
    one = sender_of(line)
    assert one == Sender(
        address=address,
        people=persons,
        homes=tuple(
            SenderHome(
                unit_id=unit_id,
                label=label,
                association_id=association_id,
                association_name=association_name,
                owned_since=owned_since,
            )
            for unit_id, label, association_id, association_name, owned_since in homes
        ),
    )
    assert (one.standing, one.name) == (standing, name)
    page = senders_of([line])
    assert list(page) == [line]
    many = page[line]
    assert many == Sender(
        address=address,
        people=persons,
        homes=tuple(
            SenderHome(
                unit_id=unit_id,
                label=label,
                association_id=association_id,
                association_name=association_name,
                owned_since=None,
            )
            for unit_id, label, association_id, association_name, _ in homes
        ),
    )
    assert (many.standing, many.name) == (standing, name)


# --- The four standings -------------------------------------------------------


@pytest.mark.django_db
def test_an_owner_of_one_home_is_owner_of_one(world: World) -> None:
    """protects=owner email rule 3: an address on the record of a person
    who owns one home today is `owner_of_one`, with that person, that home,
    its association and the first day of the ownership, and the name of the
    record;
    fails_when=`sender_of` or `senders_of` gives another standing, another
    person, another home, a first day other than the ownership's, a first
    day at all for a page of emails, or no name;
    no_claim=that the address wrote the email; one person and one home
    only.
    """
    admin = world.admin
    association_id = new_association(admin, "Larkspur Row Association")
    unit_id = _home(admin, association_id, "12")
    person_id = new_person(admin, "one.home@example.com", "Odile Sender-Test")
    set_owners(admin, unit_id, [person_id])

    _hold(
        "one.home@example.com",
        address="one.home@example.com",
        standing="owner_of_one",
        name="Odile Sender-Test",
        people=[(person_id, "Odile Sender-Test")],
        homes=[
            (unit_id, "12", association_id, "Larkspur Row Association", day(LONG_AGO))
        ],
    )


@pytest.mark.django_db
def test_an_owner_of_two_homes_is_owner_of_several(world: World) -> None:
    """protects=the standing at its edge: exactly two homes are
    `owner_of_several`, each home with its own first day, in the order of
    the association's name;
    fails_when=two homes are given as `owner_of_one`, a home is missing or
    carries the other's first day, or the two stand in the order of their
    labels or of the day their rows were written (the home written first
    and labelled `A1` stands second here);
    no_claim=the order inside one association, which the next test holds.
    """
    admin = world.admin
    zinnia = new_association(admin, "Zinnia Row Association")
    acorn = new_association(admin, "Acorn Hollow Association")
    in_zinnia = _home(admin, zinnia, "A1")
    in_acorn = _home(admin, acorn, "B2")
    person_id = new_person(admin, "two.homes@example.com", "Ignatz Sender-Test")
    set_owners(admin, in_zinnia, [person_id])
    set_owners(admin, in_acorn, [person_id], "2024-03-01")

    _hold(
        "two.homes@example.com",
        address="two.homes@example.com",
        standing="owner_of_several",
        name="Ignatz Sender-Test",
        people=[(person_id, "Ignatz Sender-Test")],
        homes=[
            (in_acorn, "B2", acorn, "Acorn Hollow Association", day("2024-03-01")),
            (in_zinnia, "A1", zinnia, "Zinnia Row Association", day(LONG_AGO)),
        ],
    )
    # A home is found among the sender's by its id, and no other is.
    sender = sender_of("two.homes@example.com")
    assert sender.home(in_acorn) == sender.homes[0]
    assert sender.home(in_zinnia) == sender.homes[1]
    assert sender.home(world.company.unit_ids[0]) is None


@pytest.mark.django_db
def test_homes_stand_by_association_name_and_then_by_label(world: World) -> None:
    """protects=the order of a sender's homes, which a page lists and a
    person chooses from: the association's name first, then the label;
    fails_when=the homes stand by label alone (`A1` would be first), by
    the association's id (the association written first is named last), by
    the association alone (`C3` was written before `B2`), or in the order
    their rows were written;
    no_claim=labels are compared as plain text, character by character,
    as Python compares them; no order of a language is claimed.
    """
    admin = world.admin
    zinnia = new_association(admin, "Zinnia Row Association")
    acorn = new_association(admin, "Acorn Hollow Association")
    a1 = _home(admin, zinnia, "A1")
    c3 = _home(admin, acorn, "C3")
    b2 = _home(admin, acorn, "B2")
    person_id = new_person(admin, "three.homes@example.com", "Wilhelmina Sender-Test")
    for unit_id in (a1, c3, b2):
        set_owners(admin, unit_id, [person_id])

    _hold(
        "three.homes@example.com",
        address="three.homes@example.com",
        standing="owner_of_several",
        name="Wilhelmina Sender-Test",
        people=[(person_id, "Wilhelmina Sender-Test")],
        homes=[
            (b2, "B2", acorn, "Acorn Hollow Association", day(LONG_AGO)),
            (c3, "C3", acorn, "Acorn Hollow Association", day(LONG_AGO)),
            (a1, "A1", zinnia, "Zinnia Row Association", day(LONG_AGO)),
        ],
    )


def _seller_and_buyer(world: World, sold_on: str) -> tuple[UUID, UUID, UUID, UUID]:
    """A home one person owned alone from LONG_AGO until `sold_on`, the day
    another person became its owner: the association, the home, the seller
    and the buyer. Before the sale the seller is held to `owner_of_one`,
    so that the rule is seen to change with the rows."""
    admin = world.admin
    association_id = new_association(admin, "Quillon Court Association")
    unit_id = _home(admin, association_id, "7")
    seller = new_person(admin, "seller@example.com", "Sunniva Sender-Test")
    buyer = new_person(admin, "buyer@example.com", "Bartholomew Sender-Test")
    set_owners(admin, unit_id, [seller])
    _hold(
        "seller@example.com",
        address="seller@example.com",
        standing="owner_of_one",
        name="Sunniva Sender-Test",
        people=[(seller, "Sunniva Sender-Test")],
        homes=[
            (unit_id, "7", association_id, "Quillon Court Association", day(LONG_AGO))
        ],
    )
    set_owners(admin, unit_id, [buyer], sold_on)
    return association_id, unit_id, seller, buyer


@pytest.mark.django_db
def test_an_ownership_that_ended_today_is_over(world: World) -> None:
    """protects=owner email rule 3 and portal rule 5: a person who owned a
    home until yesterday owns no home today, by the database's date: an
    ownership whose last day is today's date is over, and the one that
    starts today has begun;
    fails_when=the seller is still given the home, by either function (the
    page's statement left without the portal's condition of today counts
    the ended row), or is `unknown` though the address is on a record, or
    the buyer is not yet the owner;
    no_claim=the day is the database's, a day of UTC, read once here; no
    clock is set.
    """
    today = read_today()
    association_id, unit_id, seller, buyer = _seller_and_buyer(world, today.iso)

    _hold(
        "seller@example.com",
        address="seller@example.com",
        standing="owns_no_home",
        name="Sunniva Sender-Test",
        people=[(seller, "Sunniva Sender-Test")],
        homes=[],
    )
    _hold(
        "buyer@example.com",
        address="buyer@example.com",
        standing="owner_of_one",
        name="Bartholomew Sender-Test",
        people=[(buyer, "Bartholomew Sender-Test")],
        homes=[(unit_id, "7", association_id, "Quillon Court Association", today.date)],
    )


@pytest.mark.django_db
def test_an_ownership_that_ended_long_ago_is_over(world: World) -> None:
    """protects=a person whose one ownership ended long ago owns no home
    today and is still a person of the company: `owns_no_home`, never
    `unknown`;
    fails_when=either function gives the seller the home, or calls the
    seller `unknown`, or gives the buyer a first day before the sale;
    no_claim=days far in the past only.
    """
    association_id, unit_id, seller, buyer = _seller_and_buyer(world, "2024-06-01")

    _hold(
        "seller@example.com",
        address="seller@example.com",
        standing="owns_no_home",
        name="Sunniva Sender-Test",
        people=[(seller, "Sunniva Sender-Test")],
        homes=[],
    )
    _hold(
        "buyer@example.com",
        address="buyer@example.com",
        standing="owner_of_one",
        name="Bartholomew Sender-Test",
        people=[(buyer, "Bartholomew Sender-Test")],
        homes=[
            (
                unit_id,
                "7",
                association_id,
                "Quillon Court Association",
                day("2024-06-01"),
            )
        ],
    )


@pytest.mark.django_db
def test_an_ownership_that_starts_tomorrow_is_not_yet_one(world: World) -> None:
    """protects=an ownership that starts tomorrow has not begun: the buyer
    owns no home today, and the seller, whose last day is tomorrow's date,
    still owns it;
    fails_when=either function gives the buyer the home a day early, or
    takes it from the seller a day early;
    no_claim=the day is the database's, read once here; no clock is set.
    """
    today = read_today()
    association_id, unit_id, seller, buyer = _seller_and_buyer(world, today.plus(1))

    _hold(
        "buyer@example.com",
        address="buyer@example.com",
        standing="owns_no_home",
        name="Bartholomew Sender-Test",
        people=[(buyer, "Bartholomew Sender-Test")],
        homes=[],
    )
    _hold(
        "seller@example.com",
        address="seller@example.com",
        standing="owner_of_one",
        name="Sunniva Sender-Test",
        people=[(seller, "Sunniva Sender-Test")],
        homes=[
            (unit_id, "7", association_id, "Quillon Court Association", day(LONG_AGO))
        ],
    )


@pytest.mark.django_db
def test_a_person_who_lives_in_a_home_and_owns_none_owns_no_home(
    world: World,
) -> None:
    """protects=living in a home is not owning one: a resident whose record
    holds the address is `owns_no_home`, so that no figure of the home is
    theirs to be told;
    fails_when=either function reads the home from `residency`, or calls
    the resident `unknown`;
    no_claim=a resident who also owns is not written here.
    """
    admin = world.admin
    association_id = new_association(admin, "Pennywhistle Green Association")
    unit_id = _home(admin, association_id, "3")
    owner = new_person(admin, "landlord@example.com", "Leocadia Sender-Test")
    resident = new_person(admin, "tenant@example.com", "Thaddeus Sender-Test")
    set_owners(admin, unit_id, [owner])
    executed(
        "set_residency",
        {
            "unit_id": str(unit_id),
            "person_ids": [str(resident)],
            "start_date": LONG_AGO,
        },
        admin,
    )

    _hold(
        "tenant@example.com",
        address="tenant@example.com",
        standing="owns_no_home",
        name="Thaddeus Sender-Test",
        people=[(resident, "Thaddeus Sender-Test")],
        homes=[],
    )
    _hold(
        "landlord@example.com",
        address="landlord@example.com",
        standing="owner_of_one",
        name="Leocadia Sender-Test",
        people=[(owner, "Leocadia Sender-Test")],
        homes=[
            (
                unit_id,
                "3",
                association_id,
                "Pennywhistle Green Association",
                day(LONG_AGO),
            )
        ],
    )


@pytest.mark.django_db
def test_an_address_on_no_record_is_unknown(world: World) -> None:
    """protects=an address no person of the company has is `unknown`: no
    person, no home and no name, and the address in lower case;
    fails_when=either function gives `owns_no_home` for it, or a person or
    a home;
    no_claim=the fixture's people and homes are the only other rows.
    """
    _hold(
        "Nobody At All <Nobody@Example.com>",
        address="nobody@example.com",
        standing="unknown",
        name=None,
        people=[],
        homes=[],
    )


# --- Two people with one address ------------------------------------------------


@pytest.mark.django_db
def test_two_people_with_one_address_who_each_own_a_home(world: World) -> None:
    """protects=two people with one address are read as one sender who
    owns both people's homes: `owner_of_several`, no name, and both people
    in the order of their names;
    fails_when=either function gives one person's home alone, a name
    though two records hold the address, or the people in the order their
    rows were written (the one named last was written first);
    no_claim=which of the two wrote the email is not known to the product.
    """
    admin = world.admin
    association_id = new_association(admin, "Marrowfield Association")
    first_home = _home(admin, association_id, "21")
    second_home = _home(admin, association_id, "22")
    zora = new_person(admin, "shared@example.com", "Zora Sender-Test")
    abel = new_person(admin, "shared@example.com", "Abel Sender-Test")
    set_owners(admin, first_home, [zora])
    set_owners(admin, second_home, [abel], "2024-02-01")

    _hold(
        "shared@example.com",
        address="shared@example.com",
        standing="owner_of_several",
        name=None,
        people=[(abel, "Abel Sender-Test"), (zora, "Zora Sender-Test")],
        homes=[
            (
                first_home,
                "21",
                association_id,
                "Marrowfield Association",
                day(LONG_AGO),
            ),
            (
                second_home,
                "22",
                association_id,
                "Marrowfield Association",
                day("2024-02-01"),
            ),
        ],
    )


@pytest.mark.parametrize("stayed", ["Abel Sender-Test", "Zora Sender-Test"])
@pytest.mark.django_db
def test_two_people_with_one_address_who_own_one_home_together(
    world: World, stayed: str
) -> None:
    """protects=a home two people of one address own is one home,
    `owner_of_one`, and for one email its first day is the later of their
    two first days, so that no figure from before the later owner's first
    day is theirs to be told;
    fails_when=the home is counted twice and the sender is
    `owner_of_several`, or `sender_of` gives the earlier first day, or the
    first day of whichever person it read first or last (the one who
    stayed is first by name in one case and last in the other);
    no_claim=the first days are the portal's (`units_owned_today`), which
    this test reads to show that the two differ and does not work out.
    """
    admin = world.admin
    association_id = new_association(admin, "Saltmarsh Mews Association")
    unit_id = _home(admin, association_id, "5")
    people = {
        full_name: new_person(admin, "together@example.com", full_name)
        for full_name in ("Abel Sender-Test", "Zora Sender-Test")
    }
    stayer = people[stayed]
    (joiner,) = (person_id for person_id in people.values() if person_id != stayer)
    # `set_ownership` ends every open row and opens new ones: the one who
    # stays keeps their first day, by the unbroken chain, and the one who
    # joins begins on the day of the second call.
    set_owners(admin, unit_id, [stayer])
    set_owners(admin, unit_id, [stayer, joiner], "2024-06-01")
    assert ownership.units_owned_today(stayer) == {unit_id: day(LONG_AGO)}
    assert ownership.units_owned_today(joiner) == {unit_id: day("2024-06-01")}

    _hold(
        "together@example.com",
        address="together@example.com",
        standing="owner_of_one",
        name=None,
        people=[
            (people["Abel Sender-Test"], "Abel Sender-Test"),
            (people["Zora Sender-Test"], "Zora Sender-Test"),
        ],
        homes=[
            (
                unit_id,
                "5",
                association_id,
                "Saltmarsh Mews Association",
                day("2024-06-01"),
            )
        ],
    )


@pytest.mark.django_db
def test_a_co_owner_with_another_address_is_not_of_the_sender(world: World) -> None:
    """protects=the people of a sender are those whose record holds the
    address and no others: a co-owner of the home with an address of their
    own is not among them and does not move the home's first day, which is
    the sender's own, by the unbroken chain of their ownership;
    fails_when=either function counts the co-owner as a person of the
    sender, or `sender_of` gives the owner who stayed the later first day
    of the one who joined, or the one who joined the earlier first day of
    the one who stayed;
    no_claim=two owners and one change of owners; the chain itself is the
    portal's rule.
    """
    admin = world.admin
    association_id = new_association(admin, "Candlewick Close Association")
    unit_id = _home(admin, association_id, "14")
    stayer = new_person(admin, "first.owner@example.com", "Marigold Sender-Test")
    joiner = new_person(admin, "second.owner@example.com", "Peregrine Sender-Test")
    set_owners(admin, unit_id, [stayer])
    set_owners(admin, unit_id, [stayer, joiner], "2024-06-01")

    _hold(
        "first.owner@example.com",
        address="first.owner@example.com",
        standing="owner_of_one",
        name="Marigold Sender-Test",
        people=[(stayer, "Marigold Sender-Test")],
        homes=[
            (
                unit_id,
                "14",
                association_id,
                "Candlewick Close Association",
                day(LONG_AGO),
            )
        ],
    )
    _hold(
        "second.owner@example.com",
        address="second.owner@example.com",
        standing="owner_of_one",
        name="Peregrine Sender-Test",
        people=[(joiner, "Peregrine Sender-Test")],
        homes=[
            (
                unit_id,
                "14",
                association_id,
                "Candlewick Close Association",
                day("2024-06-01"),
            )
        ],
    )


# --- The address, and the fence ---------------------------------------------------


@pytest.mark.django_db
def test_a_line_with_a_name_and_capitals_finds_the_lower_case_record(
    world: World,
) -> None:
    """protects=the address is what `sender_address` takes out of the
    sender's line: a line with a name the sender gave and an address in
    capitals finds the record whose email is stored in lower case, and the
    name is the record's, never the line's;
    fails_when=either function compares the line as it was written, or
    the address in the case it was written, with the stored email, and
    finds nobody; or gives the name the sender called themself;
    no_claim=the forms of a sender's line are `sender_address`'s own, and
    its tests hold them.
    """
    admin = world.admin
    association_id = new_association(admin, "Hobblethwaite Association")
    unit_id = _home(admin, association_id, "9")
    person_id = new_person(admin, "owner@example.com", "Perpetua Sender-Test")
    set_owners(admin, unit_id, [person_id])
    assert Person.objects.get(pk=person_id).email == "owner@example.com"

    for line in ("Made Up <OWNER@Example.COM>", "OWNER@EXAMPLE.COM"):
        _hold(
            line,
            address="owner@example.com",
            standing="owner_of_one",
            name="Perpetua Sender-Test",
            people=[(person_id, "Perpetua Sender-Test")],
            homes=[
                (
                    unit_id,
                    "9",
                    association_id,
                    "Hobblethwaite Association",
                    day(LONG_AGO),
                )
            ],
        )


@pytest.mark.django_db
def test_a_person_of_another_company_with_the_address_is_not_found(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=ledger rule 8 and work rule 7 for the sender's rule: a
    person of another management company whose record holds the same
    address, and the home that person owns, are not the sender's;
    fails_when=either function, asked inside one company, gives a person,
    a home or a standing that rests on another company's rows: the address
    is `unknown` while only the other company holds it, and one person
    with one home once this company holds it too;
    no_claim=the fence is the database's, and its own tests hold it for
    every table; this test holds only that the rule asks inside it.
    """
    other = two_companies.b
    set_company(other.id)
    other_admin = staff_actor(other.admin_id)
    other_association = new_association(other_admin, "Thornapple Association")
    other_home = _home(other_admin, other_association, "40")
    other_person = new_person(
        other_admin, "both.companies@example.com", "Ottoline Sender-Test"
    )
    set_owners(other_admin, other_home, [other_person])

    def hold_theirs() -> None:
        """Inside the other company the address is that company's person's,
        with that company's home."""
        _hold(
            "both.companies@example.com",
            address="both.companies@example.com",
            standing="owner_of_one",
            name="Ottoline Sender-Test",
            people=[(other_person, "Ottoline Sender-Test")],
            homes=[
                (
                    other_home,
                    "40",
                    other_association,
                    "Thornapple Association",
                    day(LONG_AGO),
                )
            ],
        )

    hold_theirs()

    set_company(world.company.id)
    admin = world.admin
    _hold(
        "both.companies@example.com",
        address="both.companies@example.com",
        standing="unknown",
        name=None,
        people=[],
        homes=[],
    )
    association_id = new_association(admin, "Wrenfield Association")
    unit_id = _home(admin, association_id, "41")
    person_id = new_person(admin, "both.companies@example.com", "Evander Sender-Test")
    set_owners(admin, unit_id, [person_id], "2024-05-01")
    _hold(
        "both.companies@example.com",
        address="both.companies@example.com",
        standing="owner_of_one",
        name="Evander Sender-Test",
        people=[(person_id, "Evander Sender-Test")],
        homes=[
            (unit_id, "41", association_id, "Wrenfield Association", day("2024-05-01"))
        ],
    )

    # And the other company still reads its own person and home alone.
    set_company(other.id)
    hold_theirs()
    set_company(world.company.id)


# --- How the rule is asked ----------------------------------------------------------


@pytest.mark.django_db
def test_a_page_of_senders_is_two_statements_for_one_line_and_for_fifty(
    world: World,
) -> None:
    """protects=criterion 12's part of the sender's rule: `senders_of`
    reads the people of all the addresses with one statement and their
    homes of today with one more, whatever the number of lines, and sends
    none for no line;
    fails_when=`senders_of` asks once for each line, for each person or
    for each home (fifty lines of fifty owners of fifty homes would send
    more than two), sends a statement for an empty page, or gives a line
    another line's person or home;
    no_claim=the number of statements `sender_of` sends is not fixed and
    is not counted here.
    """
    admin = world.admin
    association_id = new_association(admin, "Fiftyfold Association")
    lines: list[str] = []
    expected: dict[str, Sender] = {}
    for number in range(50):
        label = f"P{number:02d}"
        address = f"page.owner.{number:02d}@example.com"
        full_name = f"Page Owner {number:02d}"
        unit_id = _home(admin, association_id, label)
        person_id = new_person(admin, address, full_name)
        set_owners(admin, unit_id, [person_id])
        line = f"{full_name} <{address}>"
        lines.append(line)
        expected[line] = Sender(
            address=address,
            people=(SenderPerson(person_id=person_id, full_name=full_name),),
            homes=(
                SenderHome(
                    unit_id=unit_id,
                    label=label,
                    association_id=association_id,
                    association_name="Fiftyfold Association",
                    owned_since=None,
                ),
            ),
        )

    with CaptureQueriesContext(connection) as for_one:
        one = senders_of(lines[:1])
    with CaptureQueriesContext(connection) as for_fifty:
        fifty = senders_of(lines)
    with CaptureQueriesContext(connection) as for_none:
        none = senders_of([])

    assert one == {lines[0]: expected[lines[0]]}
    assert fifty == expected
    assert list(fifty) == lines
    assert none == {}
    statements = [query["sql"] for query in for_fifty.captured_queries]
    assert len(for_one.captured_queries) == 2, for_one.captured_queries
    assert len(statements) == 2, statements
    assert len(for_none.captured_queries) == 0, for_none.captured_queries
    # The people first, and then their homes of today.
    assert "person" in statements[0] and "ownership" not in statements[0]
    assert "ownership" in statements[1]


@pytest.mark.django_db
def test_one_email_asks_the_portal_once_for_each_person_of_the_address(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=`sender_of` takes each home's first day from the portal's
    own `units_owned_today`, reached on its module, asked once for each
    person of the address; and `senders_of` does not ask it;
    fails_when=`sender_of` works a first day out for itself, asks for a
    person twice or for a person who does not hold the address, or
    `senders_of` asks at all;
    no_claim=the function is replaced by one that counts and then calls
    it; what it answers is the portal's.
    """
    admin = world.admin
    association_id = new_association(admin, "Countinghouse Association")
    first_home = _home(admin, association_id, "1")
    second_home = _home(admin, association_id, "2")
    abel = new_person(admin, "counted@example.com", "Abel Sender-Test")
    zora = new_person(admin, "counted@example.com", "Zora Sender-Test")
    alone = new_person(admin, "alone@example.com", "Ulrika Sender-Test")
    set_owners(admin, first_home, [abel, zora])
    set_owners(admin, second_home, [alone])

    asked: list[UUID] = []
    portal_rule = ownership.units_owned_today

    def counted(person_id: UUID) -> dict[UUID, datetime.date]:
        asked.append(person_id)
        return portal_rule(person_id)

    monkeypatch.setattr(ownership, "units_owned_today", counted)

    assert sender_of("counted@example.com").standing == "owner_of_one"
    assert sorted(asked) == sorted([abel, zora])
    asked.clear()
    assert sender_of("Ulrika <ALONE@example.com>").standing == "owner_of_one"
    assert asked == [alone]
    asked.clear()
    assert sender_of("nobody@example.com").standing == "unknown"
    assert asked == []
    page = senders_of(
        ["counted@example.com", "alone@example.com", "nobody@example.com"]
    )
    assert [sender.standing for sender in page.values()] == [
        "owner_of_one",
        "owner_of_one",
        "unknown",
    ]
    assert asked == []


@pytest.mark.django_db
def test_a_page_is_keyed_by_the_line_as_written(world: World) -> None:
    """protects=`senders_of` is keyed by the sender's line as the email
    wrote it, so that a page finds each email's sender by the line it
    holds, and two lines with one address give equal senders;
    fails_when=the page is keyed by the address, a line that was handed in
    is missing from the page, a line handed in twice makes two entries, or
    the line with a name gives another sender than the line without;
    no_claim=the sender's line is shown by the page as written; this rule
    reads it for the address and nothing else.
    """
    admin = world.admin
    association_id = new_association(admin, "Inkwell Terrace Association")
    unit_id = _home(admin, association_id, "8")
    person_id = new_person(admin, "written@example.com", "Hyacinth Sender-Test")
    set_owners(admin, unit_id, [person_id])
    with_name = "Somebody Else Entirely <Written@Example.com>"
    without_name = "written@example.com"
    stranger = "Stranger <stranger@example.com>"

    page = senders_of([with_name, stranger, without_name, with_name])

    assert list(page) == [with_name, stranger, without_name]
    assert page[with_name] == page[without_name]
    assert page[with_name] == Sender(
        address="written@example.com",
        people=(SenderPerson(person_id=person_id, full_name="Hyacinth Sender-Test"),),
        homes=(
            SenderHome(
                unit_id=unit_id,
                label="8",
                association_id=association_id,
                association_name="Inkwell Terrace Association",
                owned_since=None,
            ),
        ),
    )
    assert page[with_name].name == "Hyacinth Sender-Test"
    assert page[stranger] == Sender(address="stranger@example.com", people=(), homes=())
    assert page[stranger].standing == "unknown"
    # And one email's reading agrees with the page's, line for line.
    assert sender_of(with_name).address == sender_of(without_name).address
    assert sender_of(with_name).people == page[with_name].people
