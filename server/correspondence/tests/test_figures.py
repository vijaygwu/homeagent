"""Who may be told a home's figures, and of which day they are (criterion
5 of docs/specs/m4-2-1-owner-emails.md, owner email rule 4): a figure of
a home's account is cited in a reply only for a home the sender owns
today, by the address on that owner's record, and is of the database's
own day. Every test here is rolled back.

No test sets a clock. An ownership that ended is written with days far
in the past, and the home whose owner's first day was a month ago is
dated from the database's own date.
"""

import datetime
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import World
from conftest import executed
from correspondence.tests.commands_support import (
    DECLARATION,
    FINALIZE,
    SHEET_OF_101,
    TEXT_OF_FIGURE,
    Desk,
    digest,
    ended,
    figure_line,
    new_address,
    new_home,
    new_person,
    refused,
    section_line,
    set_owners,
)
from correspondence.tests.support import (
    database_day,
    figure,
    finalize_payload,
    part,
    reply_body,
    section,
)
from ledger.tests.books import new_association
from portal.balances import unit_activity, unit_figures
from tenancy.models import Unit


@pytest.fixture
def desk(world: World) -> Desk:
    return Desk(world)


@dataclass(frozen=True)
class Asked:
    """An email, and the home its reply would cite a figure of: the
    sender's line, the home or none, and the association the home is of."""

    from_address: str
    unit_id: UUID | None
    association_id: UUID
    refused_with: str


def _another_owners_home(desk: Desk) -> Asked:
    # The fixture's owner asks about a home of the same association that
    # another person owns.
    world = desk.world
    theirs = new_home(world, [new_person(world, new_address(world))])
    return Asked(
        desk.owner_line, theirs, desk.company.association_ids[0], "not_the_senders_home"
    )


def _a_home_of_an_owner_with_no_address(desk: Desk) -> Asked:
    # The fixture's second home, whose owner's record holds no address.
    company = desk.company
    return Asked(
        desk.owner_line,
        company.unit_ids[1],
        company.association_ids[1],
        "not_the_senders_home",
    )


def _own_home_after_the_ownership_ended(desk: Desk) -> Asked:
    # A person owned the home from 2001 to 2002, when another bought it.
    world = desk.world
    address = new_address(world)
    unit_id = new_home(world, [new_person(world, address)], since="2001-01-01")
    set_owners(world, unit_id, [new_person(world, new_address(world))], "2002-01-01")
    return Asked(
        f"A Former Owner <{address}>",
        unit_id,
        desk.company.association_ids[0],
        "not_the_senders_home",
    )


def _a_home_owned_from_a_day_to_come(desk: Desk) -> Asked:
    # A person who will own the home from the year 2999 on.
    world = desk.world
    address = new_address(world)
    unit_id = new_home(world, [new_person(world, new_address(world))])
    set_owners(world, unit_id, [new_person(world, address)], "2999-01-01")
    return Asked(
        address, unit_id, desk.company.association_ids[0], "not_the_senders_home"
    )


def _a_person_who_lives_there(desk: Desk) -> Asked:
    # A person who lives in a home another person owns, and owns none.
    world, company = desk.world, desk.company
    address = new_address(world)
    unit_id = new_home(world, [new_person(world, new_address(world))])
    executed(
        "set_residency",
        {
            "unit_id": str(unit_id),
            "person_ids": [str(new_person(world, address))],
            "start_date": "2024-01-01",
        },
        world.admin,
    )
    return Asked(address, unit_id, company.association_ids[0], "not_the_senders_home")


def _an_address_on_no_record(desk: Desk) -> Asked:
    company = desk.company
    return Asked(
        new_address(desk.world),
        company.unit_ids[0],
        company.association_ids[0],
        "not_the_senders_home",
    )


def _the_owners_name_with_another_address(desk: Desk) -> Asked:
    # The sender's line holds the name on the owner's record, and the
    # owner's address as a name, before an address on no record.
    company = desk.company
    return Asked(
        f"Alder Resident 1 {company.owner_email} <{new_address(desk.world)}>",
        company.unit_ids[0],
        company.association_ids[0],
        "not_the_senders_home",
    )


def _no_home_named(desk: Desk) -> Asked:
    return Asked(
        desk.owner_line, None, desk.company.association_ids[0], "figure_without_home"
    )


def _no_home_named_and_an_address_on_no_record(desk: Desk) -> Asked:
    return Asked(
        new_address(desk.world),
        None,
        desk.company.association_ids[0],
        "figure_without_home",
    )


CASES: list[Callable[[Desk], Asked]] = [
    _another_owners_home,
    _a_home_of_an_owner_with_no_address,
    _own_home_after_the_ownership_ended,
    _a_home_owned_from_a_day_to_come,
    _a_person_who_lives_there,
    _an_address_on_no_record,
    _the_owners_name_with_another_address,
    _no_home_named,
    _no_home_named_and_an_address_on_no_record,
]


@pytest.mark.django_db
@pytest.mark.parametrize("case", CASES, ids=[case.__name__[1:] for case in CASES])
def test_a_figure_is_cited_only_for_a_home_the_sender_owns_today(
    desk: Desk, case: Callable[[Desk], Asked]
) -> None:
    """protects=criterion 5 and owner email rule 4: a figure of a home's
    account cannot be cited as a source in a reply to a sender who does
    not own that home today, and the command holds that, not a page;
    fails_when=a reply that cites a figure is carried out, or ends as
    anything but `rejected_invalid` with `not_the_senders_home`, or with
    `figure_without_home` where no home is named, or stores a reply or a
    handling, for the home of another owner, for a home whose owner's
    record holds no address, for the sender's own home after an ownership
    that ended, for a home the sender will own from a day to come, for a
    home the sender lives in and does not own, for an address on no
    record, or for the owner's name written before another address; a
    home that is not the sender's can be named with no figure; or the
    same reply with no figure and no home, which cites a section of the
    association's documents, is refused for one of those senders;
    no_claim=each case's rows are written out above; every value a case
    cites is one that home's sheet would give its owner, so nothing but
    the home stops the reply.
    """
    company = desk.company
    asked = case(desk)
    email_id = desk.email(asked.from_address)
    # A value the home's own sheet gives its owner today: nothing is owed
    # on a home with no charge, on one that is paid ahead, and on a home
    # whose association's one month is closed with nothing billed.
    cited = part("Nothing is owed on the account.", figure("owed", "$0.00"))
    with_figure = reply_body(
        company, [cited], association_id=asked.association_id, unit_id=asked.unit_id
    )
    # The letter the reply would make, were the home the sender's; with
    # no home named there is none, and the fixture's home stands in.
    label = "101" if asked.unit_id is None else Unit.objects.get(pk=asked.unit_id).label
    letter = (
        "Nothing is owed on the account.\n"
        f"{figure_line(label, database_day(), 'owed', '$0.00')}"
    )
    desk.refuses(email_id, with_figure, digest(letter), asked.refused_with)

    # The home itself is what is refused: with no figure the reply still
    # names no home that is not the sender's.
    plain = "The community's name is set in the declaration."
    if asked.unit_id is not None:
        named = reply_body(
            company,
            [part(plain)],
            association_id=asked.association_id,
            unit_id=asked.unit_id,
        )
        desk.refuses(email_id, named, digest(plain), "not_the_senders_home")

    # What the documents say is told to anyone: the same email is
    # answered with a section and no figure, with no home named.
    documents = reply_body(company, [part(plain, section(company.document_id, "1"))])
    letter = f"{plain}\n{section_line(DECLARATION, '1', 'Name')}"
    reply = desk.carries_out(email_id, documents, digest(letter))
    assert (reply.letter, reply.unit_id, reply.as_of) == (letter, None, database_day())


@pytest.mark.django_db
def test_the_owner_of_today_is_told_the_figures_of_their_home(desk: Desk) -> None:
    """protects=criterion 5, the other side of the rule: the six figures
    of a home are cited for the person who owns it today, by the address
    on that person's record, written with a name and in capitals;
    fails_when=a reply to the fixture's owner that cites the six figures
    of the home `101`, each with the value written out here, is refused,
    stores another home, another text or another value, or its letter is
    not the six lines written out here; or the same reply is carried out
    for the home's former owner;
    no_claim=the fixture's home, 15,000 cents ahead; and a second home
    whose owner bought it in 2002 from a person who then asks about it.
    """
    company, world = desk.company, desk.world
    today = database_day()
    home = company.unit_ids[0]
    # A part cites at most five sources: the sixth figure has a part of
    # its own.
    sources = [figure(name, value) for name, value in SHEET_OF_101.items()]
    body = reply_body(
        company,
        [part("Here is your account.", *sources[:5]), part("And.", sources[5])],
        unit_id=home,
    )
    lines = [
        figure_line("101", today, name, value) for name, value in SHEET_OF_101.items()
    ]
    letter = "\n".join(("Here is your account.", *lines[:5], "", "And.", lines[5]))
    email_id = desk.email(f"MADE-UP OWNER <{company.owner_email.upper()}>")
    reply = desk.carries_out(email_id, body, digest(letter))
    assert (reply.letter, reply.unit_id, reply.as_of) == (letter, home, today)
    assert [
        source for stored_part in reply.parts for source in stored_part["sources"]
    ] == [
        {"kind": "figure", "figure": name, "text": TEXT_OF_FIGURE[name], "value": value}
        for name, value in SHEET_OF_101.items()
    ]

    # A home that changed hands in 2002: its figures go to the owner of
    # today and not to the owner before.
    before, after = new_address(world), new_address(world)
    sold = new_home(world, [new_person(world, before)], since="2001-01-01")
    set_owners(world, sold, [new_person(world, after)], "2002-01-01")
    label = Unit.objects.get(pk=sold).label
    owed = reply_body(
        company, [part("Nothing is owed.", figure("owed", "$0.00"))], unit_id=sold
    )
    letter = f"Nothing is owed.\n{figure_line(label, today, 'owed', '$0.00')}"
    desk.refuses(desk.email(before), owed, digest(letter), "not_the_senders_home")
    assert desk.carries_out(desk.email(after), owed, digest(letter)).unit_id == sold


def _days_ago(today: datetime.date, days: int) -> datetime.date:
    return today - datetime.timedelta(days=days)


def _in_words(day: datetime.date) -> str:
    """A day as a letter writes it, written here a second time."""
    return f"{day:%B} {day.day}, {day.year}"


@pytest.mark.django_db
def test_a_figures_day_is_the_databases_and_its_span_the_owners_own(
    desk: Desk,
) -> None:
    """protects=criterion 5 and portal rule 5: a reply states the figures
    the portal's reading gives the home's owner of today for the
    database's own day, counted from that owner's own first day, and its
    stored `as_of` is that day;
    fails_when=for a home whose owner's first day was a month ago, a
    reply with the figures written out here is refused, or one that
    cites the payment the earlier owner made before that day as the
    latest payment is carried out, as when the sheet is asked with no
    first day; the stored `as_of`, or the day in a figure's line, is
    another day than the database's; a stored value is not the one
    `unit_figures` and `unit_activity` give for that first day and that
    day; or a payload that holds a day, at its top or in a source, is
    taken;
    no_claim=an association made here whose books begin seventy days
    before the database's date: the earlier owner was billed 20,000 cents
    sixty days ago and paid 25,000 fifty days ago, the home changed hands
    thirty days ago, and the owner of today was billed 20,000 twenty days
    ago and has paid nothing. No clock is set: every day is counted from
    the database's own.
    """
    company, world = desk.company, desk.world
    today = database_day()
    first_day = _days_ago(today, 30)
    association_id = new_association(world.admin)
    executed(
        "set_up_ledger",
        {
            "association_id": str(association_id),
            "first_period": _days_ago(today, 70).isoformat()[:7],
            "opening_operating_cash_cents": 0,
            "opening_reserve_cash_cents": 0,
        },
        world.admin,
    )
    unit_id = new_home(
        world,
        [new_person(world, new_address(world))],
        association_id=association_id,
        since="2001-01-01",
    )
    label = Unit.objects.get(pk=unit_id).label

    def bill(days_ago: int) -> None:
        due = _days_ago(today, days_ago).isoformat()
        executed(
            "bill_assessment",
            {
                "unit_id": str(unit_id),
                "period_label": due[:7],
                "due_date": due,
                "amount_cents": 20_000,
                "reserve_cents": 0,
            },
            world.admin,
        )

    bill(60)
    executed(
        "record_owner_payment",
        {
            "unit_id": str(unit_id),
            "received_date": _days_ago(today, 50).isoformat(),
            "amount_cents": 25_000,
            "method": "check",
            "reference": "Made-up check 7",
        },
        world.admin,
    )
    address = new_address(world)
    set_owners(world, unit_id, [new_person(world, address)], first_day.isoformat())
    bill(20)

    # What the portal's reading gives this owner for the database's day:
    # 15,000 cents owed, one charge since the first day and no payment.
    figures = unit_figures(unit_id, first_day, today)
    assert (figures.has_ledger, figures.balance_cents) == (True, 15_000)
    since, more = unit_activity(unit_id, first_day, today, None, 50)
    assert more is None
    assert [(item.kind, item.date, item.amount_cents) for item in since] == [
        ("charge", _days_ago(today, 20), 20_000)
    ]
    # With no first day the earlier owner's payment would be the latest.
    ever, _ = unit_activity(unit_id, None, today, None, 50)
    assert [(item.kind, item.amount_cents) for item in ever] == [
        ("charge", 20_000),
        ("payment", 25_000),
        ("charge", 20_000),
    ]
    charged_on = _in_words(_days_ago(today, 20))
    sheet = {
        "owed": "$150.00",
        "paid_ahead": "$0.00",
        "latest_payment": "none",
        "latest_payment_day": "none",
        "latest_charge": "$200.00",
        "latest_charge_day": charged_on,
    }

    def body(values: dict[str, str]) -> dict[str, Any]:
        sources = [figure(name, value) for name, value in values.items()]
        return reply_body(
            company,
            [part("Here is your account.", *sources[:5]), part("And.", sources[5])],
            association_id=association_id,
            unit_id=unit_id,
        )

    letter = "\n".join(
        (
            "Here is your account.",
            *(
                figure_line(label, today, name, value)
                for name, value in list(sheet.items())[:5]
            ),
            "",
            "And.",
            figure_line(label, today, "latest_charge_day", charged_on),
        )
    )
    email_id = desk.email(address)

    # The earlier owner's payment is not this owner's latest payment.
    earlier = {
        **sheet,
        "latest_payment": "$250.00",
        "latest_payment_day": _in_words(_days_ago(today, 50)),
    }
    desk.refuses(email_id, body(earlier), digest(letter), "figure_changed")

    # The payload holds no day: one that does is not valid.
    right = finalize_payload(email_id, body(sheet), digest(letter))
    refused(
        FINALIZE,
        {**right, "as_of": today.isoformat()},
        desk.manager,
        "validation_error",
        "payload.as_of: extra_forbidden",
    )
    dated = body(sheet)
    dated["parts"][1]["sources"][0]["as_of"] = today.isoformat()
    refused(
        FINALIZE,
        finalize_payload(email_id, dated, digest(letter)),
        desk.manager,
        "validation_error",
        "payload.parts.1.sources.0.figure.as_of: extra_forbidden",
    )

    reply = desk.carries_out(email_id, body(sheet), digest(letter))
    assert reply.as_of == today
    assert reply.letter == letter
    assert (reply.association_id, reply.unit_id) == (association_id, unit_id)
    stored = {
        source["figure"]: source["value"]
        for stored_part in reply.parts
        for source in stored_part["sources"]
    }
    assert stored == sheet


@pytest.mark.django_db
def test_a_reply_reads_the_databases_date_once(desk: Desk) -> None:
    """protects=criterion 5 and "Commands": the day a reply's figures are
    of is the database's own, read once and handed to the sheet and to
    the letter, and no clock of the server is read for it;
    fails_when=a call of `finalize_owner_reply` that cites a figure sends
    the statement `SELECT CURRENT_DATE` not at all, as when the day is
    taken from the server's clock, or more than once, as when the sheet
    and the letter each read a day of their own; or the reply's `as_of`
    and the day in its letter are not the date the database gives;
    no_claim=no test sets a clock, so on a day when the server's clock
    and the database's date agree this test tells the two apart by the
    statement alone.
    """
    company = desk.company
    today = database_day()
    home = company.unit_ids[0]
    body = reply_body(
        company,
        [part("You are paid ahead.", figure("paid_ahead", "$150.00"))],
        unit_id=home,
    )
    letter = (
        f"You are paid ahead.\n{figure_line('101', today, 'paid_ahead', '$150.00')}"
    )
    email_id = desk.email()
    with CaptureQueriesContext(connection) as queries:
        outcome = desk.send(email_id, body, digest(letter))
    assert ended(outcome) == ("executed", None, None), outcome
    asked = [query["sql"] for query in queries if query["sql"] == "SELECT CURRENT_DATE"]
    assert len(asked) == 1
    reply = desk.carries_out(desk.email(), body, digest(letter))
    assert reply.as_of == today
    assert figure_line("101", today, "paid_ahead", "$150.00") in reply.letter
