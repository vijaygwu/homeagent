"""Who sent an owner's email: the one rule
(docs/specs/m4-2-1-owner-emails.md, "Who sent it").

The address is what `sender_address` of `agents/model.py` takes out of the
sender's line. The people are the company's `person` rows whose email
equals it. The homes are the units at least one of those people owns
today, by the portal's own rule (`portal/ownership.py`, portal rule 5).

The rule reads today from the database, as the portal does, and reads no
other clock. Its answer is stored nowhere but as a reply's `unit_id`: a
sender who sold their home yesterday owns no home today.

Whether an address really wrote an email is not known to the product. The
rule says whose record the address is on and no more. Nothing a model said
and nothing in an email's text says who sent it: `sender_address` is the
one function that reads the sender's line, for the address.

Two functions ask the rule. `senders_of` is for a page of emails: two
statements, whatever the number of emails, and its homes hold no first
day. `sender_of` is for one email, when it is read and when a reply is
finalized: the same people and the same homes, each home with the first
day of its owner's unbroken ownership, by `units_owned_today` of the
portal's module.
"""

import datetime
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from django.db import connection

from agents.model import sender_address

# The portal's rule of who owns a unit today is reached on its module at
# the time it is asked, and no name of it is bound here.
from portal import ownership
from tenancy.models import Person, Unit

Standing = Literal["owner_of_one", "owner_of_several", "owns_no_home", "unknown"]


@dataclass(frozen=True)
class SenderPerson:
    """A person whose record holds the sender's address."""

    person_id: UUID
    full_name: str


@dataclass(frozen=True)
class SenderHome:
    """A home at least one of the people owns today."""

    unit_id: UUID
    label: str
    association_id: UUID
    association_name: str
    # The first day of the owner's unbroken ownership: the later of two
    # owners' days where two of the people own the home. None where the
    # rule was asked for a page of emails.
    owned_since: datetime.date | None


@dataclass(frozen=True)
class Sender:
    """Whose record a sender's address is on, and the homes they own
    today."""

    address: str
    # In the order of their names, then of their ids.
    people: tuple[SenderPerson, ...]
    # In the order of the association's name, then of the label.
    homes: tuple[SenderHome, ...]

    @property
    def standing(self) -> Standing:
        if len(self.homes) == 1:
            return "owner_of_one"
        if len(self.homes) > 1:
            return "owner_of_several"
        return "owns_no_home" if self.people else "unknown"

    @property
    def name(self) -> str | None:
        """The sender's name for a page: the record's name where exactly
        one person has the address, and otherwise none."""
        return self.people[0].full_name if len(self.people) == 1 else None

    def home(self, unit_id: UUID) -> SenderHome | None:
        """The home of that id among the sender's, or None."""
        return next((home for home in self.homes if home.unit_id == unit_id), None)


def _people(addresses: Iterable[str]) -> dict[str, list[SenderPerson]]:
    """The company's people whose record holds one of the addresses, by
    address: one statement."""
    found: dict[str, list[SenderPerson]] = defaultdict(list)
    for person_id, full_name, email in (
        Person.objects.filter(email__in=sorted(set(addresses)))
        .order_by("full_name", "id")
        .values_list("id", "full_name", "email")
    ):
        # A row that was found by its address has one.
        assert email is not None
        found[email].append(SenderPerson(person_id=person_id, full_name=full_name))
    return found


def _in_order(homes: Iterable[SenderHome]) -> tuple[SenderHome, ...]:
    return tuple(
        sorted(
            homes, key=lambda home: (home.association_name, home.label, home.unit_id)
        )
    )


# The homes some people own today, a row for each person and home. The
# condition of today is the portal's own, written there once.
_HOMES_OF_TODAY_SQL = """
SELECT DISTINCT o.person_id, u.id, u.label, a.id, a.name
FROM ownership o
JOIN unit u ON u.id = o.unit_id
JOIN association a ON a.id = u.association_id
WHERE o.person_id = ANY(%s) AND {owns_today}
"""


def senders_of(from_addresses: Iterable[str]) -> dict[str, Sender]:
    """The sender of each of the lines, by the line as it was written: the
    people of all the addresses with one statement and their homes of
    today with one more. No statement for no line."""
    lines = list(dict.fromkeys(from_addresses))
    if not lines:
        return {}
    address_of = {line: sender_address(line) for line in lines}
    people = _people(address_of.values())
    with connection.cursor() as cursor:
        cursor.execute(
            _HOMES_OF_TODAY_SQL.format(owns_today=ownership.OWNS_TODAY_SQL),
            [[person.person_id for found in people.values() for person in found]],
        )
        owned = cursor.fetchall()
    homes_of: dict[UUID, list[SenderHome]] = defaultdict(list)
    for person_id, unit_id, label, association_id, association_name in owned:
        homes_of[person_id].append(
            SenderHome(
                unit_id=unit_id,
                label=label,
                association_id=association_id,
                association_name=association_name,
                owned_since=None,
            )
        )
    senders = {}
    for line, address in address_of.items():
        found = people.get(address, [])
        # A home two of the people own is one home.
        homes = {
            home.unit_id: home
            for person in found
            for home in homes_of[person.person_id]
        }
        senders[line] = Sender(
            address=address, people=tuple(found), homes=_in_order(homes.values())
        )
    return senders


def sender_of(from_address: str) -> Sender:
    """The sender of one line: the same people and the same homes as
    `senders_of` gives, and each home the first day of its owner's unbroken
    ownership, by `units_owned_today` of the portal's module, asked once
    for each person of the address. A home two of the people own is one
    home, with the later of their two first days."""
    address = sender_address(from_address)
    people = _people([address]).get(address, [])
    since: dict[UUID, datetime.date] = {}
    for person in people:
        for unit_id, first_day in ownership.units_owned_today(person.person_id).items():
            earlier = since.get(unit_id)
            since[unit_id] = first_day if earlier is None else max(earlier, first_day)
    homes = (
        [
            SenderHome(
                unit_id=unit.id,
                label=unit.label,
                association_id=unit.association_id,
                association_name=unit.association.name,
                owned_since=since[unit.id],
            )
            for unit in Unit.objects.filter(pk__in=list(since)).select_related(
                "association"
            )
        ]
        if since
        else []
    )
    return Sender(address=address, people=tuple(people), homes=_in_order(homes))
