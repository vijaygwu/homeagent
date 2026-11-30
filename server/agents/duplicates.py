"""The one rule of a possible duplicate
(docs/specs/i2-a-next-step-in-the-inbox.md).

Two emails of a company are a pair when both name an invoice number, the
two numbers are equal character for character, and the two senders'
addresses are equal. The rule is code and it is exact. It reads two things
that are stored of an email, the sender as written and the body, and
nothing a model said: no coding, no proposal and no payload. It reads no
subject, no day and no amount. A pair a person called different, a row of
`different_invoices`, is no pair, for good.

Beside the stand-in this is the one place where code reads an email's
text for anything but to store it, send it and show it. What it reads is
stored nowhere else and sent on to nothing: it gives the marks of the
inbox's two readings, and a yes or a no to `mark_emails_different`, the
one command that asks it. The mark warns and refuses nothing, and the
rule finds that two things are equal: it does not say that two emails are
one invoice.

For the emails of a page the database first gives the candidates with one
statement, a wider set that can never leave a pair out, and `is_pair` then
judges each. This module imports no API module and reads no record of a
vendor.
"""

from collections.abc import Sequence
from uuid import UUID

from django.db.models import Q

from agents.model import sender_address
from agents.models import DifferentInvoices, InboundEmail

# The line of a body that names the invoice's number, in these letters.
NUMBER_LABEL = "Invoice number:"

# What the rule reads of an email: the sender's address and the invoice
# number its body names. None for an email that names no number.
Named = tuple[str, str]

# The letters of other alphabets that Python writes in lower case as a
# letter of the plain one. A test holds the table to every character there
# is: the Kelvin sign is a `k`, and there is no other.
_ALSO_THAT_LETTER = {"k": "K"}
# The characters a pattern of PostgreSQL takes for more than themselves.
_PATTERN_SIGNS = ".^$*+?()[]{}|\\"


def invoice_number(body: str) -> str | None:
    """The invoice number a body names: of the first line that begins
    `Invoice number:`, in those letters, what follows the colon with the
    white space at its two ends removed. None for a body with no such
    line, and where nothing follows the colon. A line is what stands
    between two line feeds, as the stand-in reads a body's lines."""
    for line in body.split("\n"):
        if line.startswith(NUMBER_LABEL):
            return line[len(NUMBER_LABEL) :].strip() or None
    return None


def names(from_address: str, body: str) -> Named | None:
    """What the rule reads of an email: its sender's address, with no
    display name and in lower case, and the invoice number its body
    names. None for an email that names no number: it is in no pair."""
    number = invoice_number(body)
    return None if number is None else (sender_address(from_address), number)


def is_pair(first: Named | None, second: Named | None) -> bool:
    """The rule: two emails are a pair when both name a number, the two
    numbers are equal character for character, and the two senders'
    addresses are equal. Every mark and the one command that asks are
    judged here."""
    return first is not None and first == second


def ordered(email_id: UUID, other_email_id: UUID) -> tuple[UUID, UUID]:
    """A pair in its one form: the smaller id first, as the database
    compares ids, which is by their bytes, as Python compares two UUIDs."""
    if email_id < other_email_id:
        return email_id, other_email_id
    return other_email_id, email_id


def called_different(email_id: UUID, other_email_id: UUID) -> bool:
    """Whether a person has said that the two emails are different
    invoices."""
    first, second = ordered(email_id, other_email_id)
    return DifferentInvoices.objects.filter(
        first_email_id=first, second_email_id=second
    ).exists()


def are_a_pair(email_id: UUID, other_email_id: UUID) -> bool:
    """Whether the rule gives two emails of the company as a pair, by what
    is stored of each. It does not look at what a person has called
    different. An id that is no email's of the company is in no pair."""
    named = {
        found_id: names(from_address, body)
        for found_id, from_address, body in InboundEmail.objects.filter(
            pk__in=[email_id, other_email_id]
        ).values_list("id", "from_address", "body")
    }
    if email_id == other_email_id or len(named) != 2:
        return False
    return is_pair(named[email_id], named[other_email_id])


def same_letter(letter: str) -> str:
    """Every character Python writes in lower case as this small letter of
    the plain alphabet: the letter, its capital, and for `k` the Kelvin
    sign."""
    return letter + letter.upper() + _ALSO_THAT_LETTER.get(letter, "")


def sender_pattern(address: str) -> str | None:
    """A pattern of PostgreSQL that every sender as written matches whose
    address is this one, or None where no such pattern is written: for an
    address that holds anything but the printable characters of the plain
    alphabet, whose capitals a database and Python may not agree on.

    The rule compares addresses in lower case. So each letter stands for
    every character that is that letter in lower case, and every other
    character for itself. The pattern is wider than the rule and never
    narrower: it finds the address anywhere in the sender."""
    if not (address.isascii() and address.isprintable()):
        return None
    parts = []
    for character in address:
        if character.isalpha():
            parts.append(f"[{same_letter(character)}]")
        elif character in _PATTERN_SIGNS:
            parts.append("\\" + character)
        else:
            parts.append(character)
    return "".join(parts)


def _candidates(named: Sequence[Named]) -> list[InboundEmail]:
    """The company's emails that can be in a pair with an email that names
    one of these: those whose body holds one of the numbers and whose
    sender holds one of the addresses. One statement. It is a wider set
    than the rule's: a number is found anywhere in a body, and an address
    anywhere in a sender. Where one of the addresses has no pattern, the
    senders are not narrowed at all."""
    of_number = Q()
    for number in sorted({number for _, number in named}):
        of_number |= Q(body__contains=number)
    emails = InboundEmail.objects.filter(of_number)
    patterns = [sender_pattern(address) for address in sorted({a for a, _ in named})]
    if all(pattern is not None for pattern in patterns):
        emails = emails.filter(
            from_address__regex="|".join(f"(?:{p})" for p in patterns)
        )
    return list(emails)


def possible_duplicates(
    emails: Sequence[InboundEmail],
) -> dict[UUID, list[InboundEmail]]:
    """For each of these emails, the other emails of the company the rule
    gives as its pairs, less those a person called different: oldest first
    by the time each was taken in, and then by id. An email in no pair has
    an empty list.

    At most two statements, whatever the number of emails: the candidates,
    where one of the emails names a number, and the pairs that were called
    different, where the rule found a pair."""
    named = {email.id: names(email.from_address, email.body) for email in emails}
    asked = [found for found in named.values() if found is not None]
    pairs: dict[UUID, list[InboundEmail]] = {email.id: [] for email in emails}
    if not asked:
        return pairs
    candidates = _candidates(asked)
    of_candidate = {
        candidate.id: names(candidate.from_address, candidate.body)
        for candidate in candidates
    }
    for email in emails:
        pairs[email.id] = [
            candidate
            for candidate in candidates
            if candidate.id != email.id
            and is_pair(named[email.id], of_candidate[candidate.id])
        ]
    in_a_pair = {email_id for email_id, others in pairs.items() if others} | {
        other.id for others in pairs.values() for other in others
    }
    if not in_a_pair:
        return pairs
    different = set(
        DifferentInvoices.objects.filter(
            Q(first_email_id__in=in_a_pair) | Q(second_email_id__in=in_a_pair)
        ).values_list("first_email_id", "second_email_id")
    )
    return {
        email_id: sorted(
            (other for other in others if ordered(email_id, other.id) not in different),
            key=lambda other: (other.created_at, other.id),
        )
        for email_id, others in pairs.items()
    }
