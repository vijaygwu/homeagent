"""Whether two names are one (criterion 15 of
docs/specs/v3-insurance-required.md)."""

import itertools

import pytest

from vendors.names import same_name
from world.generator import generate


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("Bright Roofs", "bright ROOFS"),
        ("Bright Roofs, L.L.C.", "Bright Roofs LLC"),
        ("Bright Roofs,LLC", "Bright Roofs LLC"),
        ("Bright Roofs,LLC", "Bright Roofs"),
        ("Harris,Chan and Sons", "Harris, Chan and Sons"),
        ("Bright Roofs Inc.", "Bright Roofs"),
        ("Bright Roofs Incorporated", "Bright Roofs Ltd"),
        ("Bright Roofs Corp", "Bright Roofs Corporation"),
        ("Bright Roofs Co.", "Bright Roofs Company"),
        ("Bright Roofs PLC", "Bright Roofs Limited"),
        ("Bright Roofs LLP", "Bright Roofs LP"),
        ("Harris & Sons", "Harris and Sons"),
        ("Harris&Sons", "Harris and Sons"),
        ("O'Neill Paving", "O\u2019Neill Paving"),
        ("ONeill Paving", "O'Neill Paving"),
        ("Chan-Mitchell", "Chan Mitchell"),
        ("Chan\u2010Mitchell", "Chan-Mitchell"),
        ("  Bright   Roofs ", "Bright Roofs"),
        ("Robinson Group 2 LLC", "Robinson Group 2"),
    ],
)
def test_two_ways_to_write_one_name(a: str, b: str) -> None:
    """protects=a name written another way is not shown as another name;
    fails_when=the letter case, a dot, a comma, an apostrophe, "&", a
    hyphen, white space or one ending tells the two apart;
    no_claim=the pairs listed here.
    """
    assert same_name(a, b) and same_name(b, a)


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("Robinson Group", "Robinson Group 2"),
        ("Robinson Group 2", "Robinson Group 3"),
        ("Bright Roofs LLC", "Harris Group"),
        # One ending is left off and no more.
        ("Bright Roofs Company LLC", "Bright Roofs"),
        # An ending is one where it stands last, and is no part of a word.
        ("Limited Roofs", "Roofs"),
        ("Bright Costco", "Bright Cost"),
        # A name that is an ending is a name.
        ("Limited", "Company"),
    ],
)
def test_two_names(a: str, b: str) -> None:
    """protects=two names stay two: a number is kept, and one ending alone
    is left off;
    fails_when=two of these are said to be one;
    no_claim=the pairs listed here.
    """
    assert not same_name(a, b) and not same_name(b, a)


def test_no_two_vendors_of_the_world_are_one() -> None:
    """protects=criterion 15: the rule makes no two of the world's vendors
    the same;
    fails_when=two of the 122 names are said to be one;
    no_claim=seed 1 at full scale.
    """
    names = [vendor["name"] for vendor in generate(1, "full")[0]["vendors"]]
    assert len(names) == 122
    assert [pair for pair in itertools.combinations(names, 2) if same_name(*pair)] == []
