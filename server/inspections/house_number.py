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
