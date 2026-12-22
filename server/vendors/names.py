"""Whether two names of a vendor are one name
(docs/specs/v3-insurance-required.md, "The name").

A certificate names the insured as its insurer wrote it, and the product
names the vendor as a person typed it. This compares the two and decides
nothing: a name that differs is shown for a person to read, since a trading
name is often not the legal one."""

import re

# The endings that say what kind of a company it is. One of them is left
# off a name, where it stands last and something stands before it.
ENDINGS = frozenset(
    {
        "llc",
        "inc",
        "incorporated",
        "ltd",
        "limited",
        "plc",
        "corp",
        "corporation",
        "co",
        "company",
        "llp",
        "lp",
    }
)
# Dots and apostrophes, straight and curled, are passed over: so "L.L.C." is
# "LLC".
_PASSED_OVER = re.compile(r"[.'\u2018\u2019\u02bc]")
# A comma is a space, since a name can be written with none after it, and so
# is a hyphen, also the two that are drawn as one.
_SPACES = re.compile(r"[,\u2010\u2011-]")


def _compared(name: str) -> tuple[str, ...]:
    """The words of a name as they are compared."""
    text = _PASSED_OVER.sub("", name.casefold()).replace("&", " and ")
    words = _SPACES.sub(" ", text).split()
    if len(words) > 1 and words[-1] in ENDINGS:
        del words[-1]
    return tuple(words)


def same_name(a: str, b: str) -> bool:
    """Whether two names are one, with the letter case, dots and
    apostrophes passed over, "&" as "and", a comma and a hyphen as a space,
    and one ending left off. A number is never left off."""
    return _compared(a) == _compared(b)
