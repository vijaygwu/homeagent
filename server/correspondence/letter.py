"""The letter of a reply: the one place that writes one
(docs/specs/m4-2-1-owner-emails.md, "The letter").

For each part, in order: the answer, then one line for each of its
sources, in order, and a blank line between two parts. The letter holds
nothing else: no greeting, no name of the owner or of the writer, no
closing, no subject, and nothing of the email's own text. A part's point
is for the staff and is not in it. A person adds a greeting and a
signature when they send it: the product sends nothing.

Nothing here reads a clock or a database. `reply_draft` of
`correspondence/rules.py` hands in the parts as they are stored, each
figure with the text the home's sheet gave it, the titles and the headings
of the cited sections, the home's label and the day the figures are of.
The letter states what a person wrote and where they said it is written;
that an answer says what its section says is a person's reading.
"""

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from inspections.letter import Dated, day_in_words


@dataclass(frozen=True)
class Cited:
    """What a letter writes of a cited section: its document's title and
    its own heading."""

    title: str
    heading: str


def section_key(document_id: Any, number: str) -> tuple[str, str]:
    """The key a cited section is handed in under: the document's id as
    text, and the section's number."""
    return (str(document_id), number)


def with_plain_line_ends(answer: str) -> str:
    """An answer as a letter holds it: `\\r\\n` and a `\\r` alone each
    become `\\n`, and nothing else is changed."""
    return answer.replace("\r\n", "\n").replace("\r", "\n")


def _source_line(
    source: Mapping[str, Any],
    sections: Mapping[tuple[str, str], Cited],
    home: str | None,
    as_of: Dated,
) -> str:
    if source["kind"] == "section":
        cited = sections[section_key(source["document_id"], source["section"])]
        return f"Source: {cited.title}, section {source['section']}, {cited.heading}."
    return (
        f"Source: your account for home {home}, as of {day_in_words(as_of)}. "
        f"{source['text']}: {source['value']}."
    )


def reply_letter(
    parts: Sequence[Mapping[str, Any]],
    sections: Mapping[tuple[str, str], Cited],
    home: str | None,
    as_of: Dated,
) -> str:
    """The letter of a reply. `parts` are the parts as they are stored,
    `sections` holds every section a part cites under `section_key`,
    `home` is the label of the home whose account a figure is of, or None
    for a reply that names none, and `as_of` the day the figures are of.
    Line ends are `\\n`."""
    return "\n\n".join(
        "\n".join(
            (
                with_plain_line_ends(part["answer"]),
                *(
                    _source_line(source, sections, home, as_of)
                    for source in part["sources"]
                ),
            )
        )
        for part in parts
    )


def letter_sha256(letter: str) -> str:
    """What binds the letter a person read to the reply they finalize: the
    SHA-256 of the letter as UTF-8."""
    return hashlib.sha256(letter.encode("utf-8")).hexdigest()
