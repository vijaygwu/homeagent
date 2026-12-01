"""The letter of a notice: the one place that writes one
(docs/specs/m4-7-1-inspections.md, "The letter").

A letter says who writes and on whose behalf, the day it carries, the home
it goes to, what was seen and on which day, the rule's own section in the
association's own wording, and the day to put it right by. It states no
fine, no hearing, no law and no consequence, and names no person. It is
code that writes it: no model does.

Nothing here reads a clock or a database. A caller hands in every word and
every day, and the letter is stored and shown as text.
"""

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from inspections.kinds import ABOUT


class Dated(Protocol):
    """A day, as far as a letter asks one: its year, its month and its day
    of the month. A date is one; so is the day the world's file holds as
    text, which is why no calendar type is named here."""

    @property
    def year(self) -> int: ...

    @property
    def month(self) -> int: ...

    @property
    def day(self) -> int: ...


MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


def day_in_words(day: Dated) -> str:
    """A day as a letter writes it: the month's English name, the day with
    no zero before it, a comma and the year."""
    return f"{MONTHS[day.month - 1]} {day.day}, {day.year}"


@dataclass(frozen=True)
class Seen:
    """One sighting a letter reports: the day its round was walked, and
    what was seen."""

    day: Dated
    observation: str


@dataclass(frozen=True)
class Home:
    """The home a letter goes to."""

    label: str
    street: str
    city: str
    postal_code: str


@dataclass(frozen=True)
class Quoted:
    """The rule a letter quotes: what `rule_text` gives for the rule line
    that stands."""

    title: str
    number: str
    heading: str
    body: str


def notice_letter(
    *,
    company: str,
    association: str,
    home: Home,
    number: int,
    kind: str,
    notice_date: Dated,
    cure_by: Dated,
    sightings: Sequence[Seen],
    rule: Quoted,
) -> str:
    """The letter of a notice, its paragraphs divided by one empty line.
    `sightings` are in their order, the first seen first, and there is one
    at least."""
    first, *later = sightings
    seen = (
        f"On {day_in_words(first.day)}, during an inspection of the community, "
        f"this was seen at the home: {first.observation}"
    )
    for again in later:
        seen += f" It was seen again on {day_in_words(again.day)}: {again.observation}"
    paragraphs = (
        f"{company}\nOn behalf of {association}",
        day_in_words(notice_date),
        f"To the owner of {home.label}, {home.street}, {home.city} {home.postal_code}",
        f"Notice {number} about {ABOUT[kind]}",
        seen,
        f"{rule.title}, section {rule.number}, {rule.heading}, says:",
        rule.body,
        f"Please put this right by {day_in_words(cure_by)}.",
        (
            "If you have put it right already, or if you believe this notice "
            f"is a mistake, contact {company}."
        ),
    )
    return "\n\n".join(paragraphs)


def notice_sha256(letter: str, photograph_id: UUID) -> str:
    """What binds a draft to the notice a person then makes: the SHA-256
    of the letter followed by one line with the id of the notice's
    photograph. So a draft binds the evidence as well as the words."""
    text = f"{letter}\n{photograph_id}\n"
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
