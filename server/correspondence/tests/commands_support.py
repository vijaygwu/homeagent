"""What the tests of the three commands of owners' emails share, beside
`support.py`: a desk a person finalizes replies at, a call that must be
refused and store nothing, the lines of a letter written out a second
time, people and homes made for a test, and the papers of a letter that is
too long.

Not a test module. Every name, address and text here is made up.

The lines of a letter are written here again, apart from
`correspondence/letter.py`, so that a test holds a stored letter to text
it wrote itself. The fixture's home `101` is 15,000 cents ahead: its six
figures are written out below.
"""

import datetime
import hashlib
from dataclasses import dataclass
from functools import cached_property
from typing import Any
from uuid import UUID

from actions.actor import Actor
from actions.execute import CommandOutcome
from actions.tests.world import World, audit_entry_of, table_counts
from conftest import ApiClient, CompanyData, executed, run_command
from correspondence.models import OwnerEmailHandling, OwnerReply
from correspondence.tests.support import (
    correspondence_rows,
    finalize_payload,
    read_letter,
    receive,
)
from inspections.letter import day_in_words
from ledger.tests.books import new_association

RECEIVE = "receive_owner_email"
FINALIZE = "finalize_owner_reply"
SET_ASIDE = "set_owner_email_aside"
# The two commands only a person carries out.
PERSON_ONLY = (FINALIZE, SET_ASIDE)
THE_THREE_ROLES = frozenset({"admin", "manager", "accountant"})

# The ten refusals of `finalize_owner_reply`, in the order of the spec's
# table, written out here and not read from the code.
REFUSALS_IN_ORDER = (
    "already_finished",
    "wrong_association",
    "not_the_senders_home",
    "figure_without_home",
    "no_books",
    "unknown_source",
    "replaced_source",
    "figure_changed",
    "letter_too_long",
    "another_letter",
)

# The six figures of the fixture's home `101` for its owner, on any day
# from 2025-01-10 on: billed 30,000 cents due 2025-01-01, paid 45,000 on
# 2025-01-10.
SHEET_OF_101 = {
    "owed": "$0.00",
    "paid_ahead": "$150.00",
    "latest_payment": "$450.00",
    "latest_payment_day": "January 10, 2025",
    "latest_charge": "$300.00",
    "latest_charge_day": "January 1, 2025",
}
# What a letter calls each figure.
TEXT_OF_FIGURE = {
    "owed": "Amount owed",
    "paid_ahead": "Amount paid ahead",
    "latest_payment": "Latest payment received",
    "latest_payment_day": "Day of the latest payment",
    "latest_charge": "Latest charge",
    "latest_charge_day": "Day the latest charge was due",
}

LONG_AGO = "2024-01-01"

# The fixture's two documents of its first association: the declaration,
# whose section 1, "Name", is in force and whose section 2, "Pets", the
# amendment has replaced, and the amendment, whose own section 2 is in
# force.
DECLARATION = "Declaration of Alder Association 1"
AMENDMENT = "First Amendment to Declaration of Alder Association 1"


def digest(letter: str) -> str:
    """The SHA-256 of a letter as UTF-8, as lowercase hexadecimal."""
    return hashlib.sha256(letter.encode("utf-8")).hexdigest()


# A digest of the right form that is no letter's of any test.
ANOTHER_DIGEST = digest("This is another letter.")


def section_line(title: str, number: str, heading: str) -> str:
    """The line a letter holds for a section it cites."""
    return f"Source: {title}, section {number}, {heading}."


def figure_line(label: str, as_of: datetime.date, name: str, value: str) -> str:
    """The line a letter holds for a figure it cites, of a home and a
    day."""
    return (
        f"Source: your account for home {label}, as of {day_in_words(as_of)}. "
        f"{TEXT_OF_FIGURE[name]}: {value}."
    )


def text_of(opening: str, length: int) -> str:
    """A made-up text of exactly `length` characters that begins with
    `opening` and ends in no white space, which a payload would remove."""
    assert length >= len(opening)
    text = (opening + " and so on" * length)[:length]
    return f"{text[:-1]}." if text.endswith(" ") else text


def ended(outcome: CommandOutcome) -> tuple[str, str | None, str | None]:
    """How a call ended: its outcome, its code and its detail."""
    return (outcome.outcome, outcome.error_code, outcome.detail)


def state() -> tuple[dict[str, list[tuple[Any, ...]]], dict[str, int]]:
    """Every row of the three tables, and the row count of every fenced
    table, as the company that is set sees them."""
    return correspondence_rows(), table_counts()


def refused(
    command: str,
    payload: dict[str, Any],
    actor: Actor,
    code: str,
    detail: str | None = None,
) -> CommandOutcome:
    """Send a call that must end `rejected_invalid` with that code and
    that detail, a bare code's detail being the code itself. Its audit
    entry says the same, and the call stores nothing but that entry: no
    email, no reply, no handling, no stored result."""
    rows, counts = state()
    outcome = run_command(command, payload, actor)
    said = code if detail is None else detail
    assert (*ended(outcome), outcome.result) == (
        "rejected_invalid",
        code,
        said,
        None,
    ), outcome
    entry = audit_entry_of(outcome)
    assert (
        entry.command_name,
        entry.outcome,
        entry.error_code,
        entry.error_detail,
        entry.actor_type,
        entry.actor_id,
    ) == (command, "rejected_invalid", code, said, actor.type, actor.id)
    assert state() == (rows, {**counts, "audit_entry": counts["audit_entry"] + 1})
    return outcome


def denied(command: str, payload: dict[str, Any], actor: Actor) -> CommandOutcome:
    """Send a call that must end `denied_permission` with `forbidden`, and
    store nothing but its audit entry."""
    rows, counts = state()
    outcome = run_command(command, payload, actor)
    assert (*ended(outcome), outcome.result) == (
        "denied_permission",
        "forbidden",
        "forbidden",
        None,
    ), outcome
    entry = audit_entry_of(outcome)
    assert (entry.command_name, entry.outcome, entry.error_code) == (
        command,
        "denied_permission",
        "forbidden",
    )
    assert state() == (rows, {**counts, "audit_entry": counts["audit_entry"] + 1})
    return outcome


# --- People and homes ------------------------------------------------------------


def new_person(world: World, email: str | None = None) -> UUID:
    """A new person of the company, with that address on their record or
    with none."""
    payload: dict[str, Any] = {"full_name": f"Made-up Person {world.number()}"}
    if email is not None:
        payload["email"] = email
    return UUID(executed("create_person", payload, world.admin)["person_id"])


def new_address(world: World) -> str:
    """An address no record of the fixture holds."""
    return f"made-up-{world.number()}@owners.example.com"


def set_owners(
    world: World, unit_id: UUID, person_ids: list[UUID], since: str = LONG_AGO
) -> None:
    """Make those people the owners of a home from a day on, which ends
    the ownership of whoever owned it before on that day."""
    executed(
        "set_ownership",
        {
            "unit_id": str(unit_id),
            "person_ids": [str(person_id) for person_id in person_ids],
            "start_date": since,
        },
        world.admin,
    )


def new_home(
    world: World,
    owners: list[UUID],
    *,
    association_id: UUID | None = None,
    since: str = LONG_AGO,
) -> UUID:
    """A new home of the fixture's first association, or of another, that
    those people own from a day on."""
    unit_id = world.fresh_unit(association_id)
    set_owners(world, unit_id, owners, since)
    return unit_id


def home_with_no_books(world: World, owners: list[UUID]) -> tuple[UUID, UUID]:
    """A new association with no books, and a home of it those people
    own: the association's id and the home's."""
    association_id = new_association(world.admin)
    return association_id, new_home(world, owners, association_id=association_id)


# --- The desk --------------------------------------------------------------------


@dataclass
class Desk:
    """The fixture's company as a manager works on its owners' emails."""

    world: World

    @property
    def company(self) -> CompanyData:
        return self.world.company

    @property
    def manager(self) -> Actor:
        return self.world.actors["manager"]

    @cached_property
    def client(self) -> ApiClient:
        """The manager, signed in."""
        return self.world.client("manager")

    @property
    def owner_line(self) -> str:
        """A sender's line that holds the address of the fixture's first
        person, who owns the home `101`."""
        return f"Made-up Owner <{self.company.owner_email}>"

    def email(self, from_address: str | None = None) -> UUID:
        """Take an email in: from the owner of `101`, or from that line."""
        return receive(self.manager, from_address or self.owner_line)

    def letter(self, email_id: UUID, body: dict[str, Any]) -> tuple[str, str]:
        """The letter the reading gives for a reply, and its digest."""
        read = read_letter(self.client, email_id, body)
        assert read.status_code == 200, read.content
        return read.json()["letter"], read.json()["letter_sha256"]

    def send(
        self,
        email_id: UUID,
        body: dict[str, Any],
        letter_sha256: str,
        actor: Actor | None = None,
    ) -> CommandOutcome:
        """Send `finalize_owner_reply`, as the manager or as that actor."""
        return run_command(
            FINALIZE,
            finalize_payload(email_id, body, letter_sha256),
            actor or self.manager,
        )

    def refuses(
        self,
        email_id: UUID,
        body: dict[str, Any],
        letter_sha256: str,
        code: str,
        detail: str | None = None,
    ) -> CommandOutcome:
        """The manager's reply is refused with that code and detail, says
        so in its audit entry, and stores nothing."""
        return refused(
            FINALIZE,
            finalize_payload(email_id, body, letter_sha256),
            self.manager,
            code,
            detail,
        )

    def carries_out(
        self, email_id: UUID, body: dict[str, Any], letter_sha256: str
    ) -> OwnerReply:
        """The manager's reply is carried out: the reply it stored, with
        the email's one handling beside it."""
        outcome = self.send(email_id, body, letter_sha256)
        assert ended(outcome) == ("executed", None, None), outcome
        assert outcome.result is not None
        reply = OwnerReply.objects.get(email_id=email_id)
        assert outcome.result == {
            "reply_id": str(reply.id),
            "letter_sha256": letter_sha256,
        }
        assert reply.letter_sha256 == letter_sha256 == digest(reply.letter)
        handling = OwnerEmailHandling.objects.get(email_id=email_id)
        assert (handling.kind, handling.reply_id, handling.staff_user_id) == (
            "replied",
            reply.id,
            self.manager.id,
        )
        return reply


# --- A letter that is too long ---------------------------------------------------


@dataclass(frozen=True)
class LongPapers:
    """A document of the fixture's first association whose title and five
    headings are each as long as a document allows, 200 characters."""

    document_id: UUID
    title: str
    # Of the sections `1` to `5`.
    headings: tuple[str, ...]

    def sources(self) -> list[dict[str, Any]]:
        """The five sections, as a part cites them."""
        return [
            {
                "kind": "section",
                "document_id": str(self.document_id),
                "section": str(number),
            }
            for number in range(1, len(self.headings) + 1)
        ]

    def parts(self, answers: list[str]) -> list[dict[str, Any]]:
        """A part for each answer, each citing the five sections."""
        return [
            {"point": None, "answer": answer, "sources": self.sources()}
            for answer in answers
        ]

    def letter(self, answers: list[str]) -> str:
        """The letter of those parts, written out here: each answer, a
        line for each of its five sources, and a blank line between two
        parts."""
        lines = [
            section_line(self.title, str(number), heading)
            for number, heading in enumerate(self.headings, start=1)
        ]
        return "\n\n".join("\n".join((answer, *lines)) for answer in answers)


def long_papers(world: World) -> LongPapers:
    """Record the long document, as the admin, under a title of its own:
    a title names one document of an association."""
    title = text_of(
        f"Rules {world.number()} of a made-up community about nearly everything", 200
    )
    headings = tuple(
        text_of(f"Heading {number} of a section that has a great deal to say", 200)
        for number in range(1, 6)
    )
    assert {len(title), *(len(heading) for heading in headings)} == {200}
    document_id = executed(
        "record_document",
        {
            "association_id": str(world.association_id),
            "kind": "rules",
            "title": title,
            "effective_date": "2021-06-01",
            "sections": [
                {"number": str(number), "heading": heading, "body": "A made-up rule."}
                for number, heading in enumerate(headings, start=1)
            ],
        },
        world.admin,
    )["document_id"]
    return LongPapers(document_id=UUID(document_id), title=title, headings=headings)


def twelve_answers(last: int, others: int = 2_883) -> list[str]:
    """Twelve answers, the first eleven of 2,883 characters, or of
    `others`, and the last of `last`."""
    return [
        *(
            text_of(f"Answer {number:02d} of a long reply", others)
            for number in range(1, 12)
        ),
        text_of("The last answer of a long reply", last),
    ]
