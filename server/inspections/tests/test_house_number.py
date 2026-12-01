"""The number a home shows (docs/specs/m4-7-1-inspections.md, "One rule
each"): the digits its street begins with, as text, with their zeros, or
none.

No test here asks a database. Every street is made up.
"""

from inspections.house_number import house_number


def test_the_number_is_the_digits_a_street_begins_with() -> None:
    """protects=a home's number is read one way: the digits its street
    begins with, as they are written, so a picture's plate and a later
    check of it show the number the home's record holds;
    fails_when=a zero at the front is dropped, as when the digits are
    read as a whole number; digits further on in the street are added or
    taken in their place; the number stops before its last digit or goes
    on past it; or the answer is a number and not text;
    no_claim=the streets written out here, which begin with the ten
    digits of ASCII; a digit of another script is not held either way.
    """
    for street, number in (
        ("961 Ashlee Grove", "961"),
        ("0616 Maria Junctions", "0616"),
        ("0042 Linden Row", "0042"),
        ("000 Zero Way", "000"),
        ("7 Elm Court", "7"),
        ("1234567890 Long Road", "1234567890"),
        # The digits end where another character begins.
        ("12B Oak Lane", "12"),
        ("12-14 Oak Lane", "12"),
        ("12, Oak Lane", "12"),
        ("12.5 Mile Road", "12"),
        # Digits further on are no part of it.
        ("40 Route 66", "40"),
        ("05 5th Street", "05"),
        # A street that is digits and nothing else.
        ("0042", "0042"),
    ):
        found = house_number(street)
        assert found == number, street
        assert isinstance(found, str), street


def test_a_street_that_begins_with_no_digit_has_no_number() -> None:
    """protects=a home whose street begins with no digit shows no number,
    and none is made up for it from digits that stand elsewhere;
    fails_when=digits in the middle or at the end of a street are given,
    a space or a sign before the digits is passed over, or an empty
    street gives an empty text and not none;
    no_claim=the streets written out here.
    """
    for street in (
        "Maple Street",
        "Maple Street 12",
        "Unit 4, 12 Oak Lane",
        "Route 66",
        "No. 12 Oak Lane",
        "#12 Oak Lane",
        " 12 Oak Lane",
        "-12 Oak Lane",
        "+12 Oak Lane",
        "",
        " ",
    ):
        assert house_number(street) is None, repr(street)
