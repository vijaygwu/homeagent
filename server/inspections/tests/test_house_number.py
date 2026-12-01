"""The number a home shows (docs/specs/m4-7-1-inspections.md, "One rule
each"): the digits its street begins with, as text, with their zeros, or
none. And whether two numbers are the same number
(docs/specs/m4-7-2-photograph-reading.md): as whole numbers, with the
zeros before them dropped.

No test here asks a database. Every street is made up.
"""

from inspections.house_number import house_number, same_number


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


def test_two_numbers_are_the_same_as_whole_numbers() -> None:
    """protects=criterion 5 of docs/specs/m4-7-2-photograph-reading.md and
    inspection rule 20: the number read in a picture is held to the
    home's in one place, as whole numbers, with the zeros before them
    dropped, so that "0616" read as "616" is the home's and "0617" is
    not;
    fails_when=two texts of digits that are one whole number are called
    different, as when they are compared as texts; two that are two
    numbers are called the same, as when one is held to the other's
    beginning or its end, or only their lengths are compared; or zeros
    alone are not the number nothing;
    no_claim=the pairs written out here, each asked both ways round.
    """
    for one, other in (
        ("0616", "616"),
        ("0616", "0616"),
        ("616", "616"),
        ("00616", "616"),
        ("0042", "42"),
        ("7", "07"),
        ("0", "0"),
        ("000", "0"),
        ("00000000000000000042", "42"),
        ("12345678901234567890", "12345678901234567890"),
    ):
        assert same_number(one, other) is True, (one, other)
        assert same_number(other, one) is True, (one, other)
    for one, other in (
        ("0616", "0617"),
        ("616", "617"),
        ("0616", "6160"),
        ("616", "61"),
        ("616", "16"),
        ("616", "1616"),
        ("0616", "0"),
        ("42", "24"),
        ("100", "10"),
        ("100", "001"),
        ("12345678901234567890", "12345678901234567891"),
    ):
        assert same_number(one, other) is False, (one, other)
        assert same_number(other, one) is False, (one, other)


def test_a_text_that_is_no_number_is_the_same_as_nothing() -> None:
    """protects=inspection rule 20: a picture's number that is none, or
    is not digits, is never taken for the home's, and the comparison
    never raises on what a model sent;
    fails_when=a text with a letter, a sign, a space, a point, a digit
    of another script or nothing in it is called the same as a number,
    as itself among them, or the comparison raises;
    no_claim=the texts written out here, each held against itself,
    against the number its digits would be and against "616", both ways
    round.
    """
    for odd in (
        "",
        " ",
        "616a",
        "a616",
        "6 16",
        " 616",
        "616 ",
        "-616",
        "+616",
        "616.0",
        "6,16",
        "0x268",
        "六一六",
        "٦١٦",
        "６１６",
        "616\n",
    ):
        for number in (odd, "616", "0616", "0"):
            assert same_number(odd, number) is False, (odd, number)
            assert same_number(number, odd) is False, (odd, number)
