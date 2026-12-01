"""The number a home shows: one rule, written here once
(docs/specs/m4-7-1-inspections.md).

A home has no field for its number. It is the digits its street begins
with, as they are written, with their zeros. The world's scenes ask here
for the number a picture shows on its plate.
"""

import re

_DIGITS = re.compile(r"[0-9]+")


def house_number(street: str) -> str | None:
    """The digits `street` begins with, as text, or None where it begins
    with none."""
    found = _DIGITS.match(street)
    return found.group() if found else None


def same_number(one: str, other: str) -> bool:
    """Whether two numbers are the same number: each a text of the digits
    0 to 9, compared as whole numbers, with the zeros before them dropped.
    "0616" and "616" are the same; "0616" and "0617" are not. A text that
    holds anything but digits, or none, is the same as nothing.

    The one place that compares the number read in a picture with a
    home's (docs/specs/m4-7-2-photograph-reading.md): the world's right
    reading and the runner's check both ask here."""
    if not _DIGITS.fullmatch(one) or not _DIGITS.fullmatch(other):
        return False
    return int(one) == int(other)
