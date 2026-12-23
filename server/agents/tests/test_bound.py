"""The exact bound on how often an agent is wrong
(docs/specs/a1-agent-track-record.md, criterion 11). No test here needs a
database."""

import ast
from fractions import Fraction
from math import comb
from pathlib import Path

import pytest

from agents import bound
from agents.bound import most_in_100

# The spec's table: the count checked, and the bound with none, one, two and
# three wrong. It was worked out outside the product.
TABLE = {
    1: (95, 100),
    3: (64, 87, 99, 100),
    20: (14, 22, 29, 35),
    58: (6, 8, 11, 13),
    59: (5, 8, 11, 13),
    92: (4, 6, 7, 9),
    93: (4, 5, 7, 9),
    124: (3, 4, 5, 7),
    500: (1, 1, 2, 2),
}


def plainly(checked: int, wrong: int) -> int:
    """The bound as its sentence says it: the first p of 1 to 99 whose
    chance of `wrong` or fewer wrong is at most 1 in 20."""
    for p in range(1, 100):
        share = Fraction(p, 100)
        chance = sum(
            (
                comb(checked, i) * share**i * (1 - share) ** (checked - i)
                for i in range(wrong + 1)
            ),
            Fraction(0),
        )
        if chance <= Fraction(1, 20):
            return p
    return 100


def as_it_was(checked: int, wrong: int) -> int:
    """The bound with every term made anew from the formula of the spec, in
    whole numbers."""
    for p in range(1, 100):
        done_as_well = sum(
            comb(checked, i) * p**i * (100 - p) ** (checked - i)
            for i in range(wrong + 1)
        )
        if 20 * done_as_well <= 100**checked:
            return p
    return 100


@pytest.mark.parametrize(
    ("checked", "wrong", "bound_is"),
    [(n, k, p) for n, row in TABLE.items() for k, p in enumerate(row)],
)
def test_the_table_of_the_spec(checked: int, wrong: int, bound_is: int) -> None:
    """protects=the page says what the count proves and no more;
    fails_when=one number of the spec's table comes out another way;
    no_claim=that checks are alike and independent, which the bound takes as
    given."""
    assert most_in_100(checked, wrong) == bound_is


def test_it_is_the_plain_sum() -> None:
    """protects=the halving finds the first p and not another;
    fails_when=any count of 1 to 200 with 0 to 5 wrong differs from the sum
    written plainly with exact fractions; no_claim=counts above 200, but for
    the table's 500."""
    for checked in range(1, 201):
        for wrong in range(min(checked, 5) + 1):
            assert most_in_100(checked, wrong) == plainly(checked, wrong), (
                checked,
                wrong,
            )


def test_a_carried_term_is_the_term_made_anew() -> None:
    """protects=the sum is exact though each term comes of the one before;
    fails_when=for a count of 1 to 40 and any p a carried term leaves a
    remainder or is not the formula's; or the bound is another than the
    formula's for a count of 1 to 80 with any number wrong, or for one of the
    larger counts with few, some, half or all wrong;
    no_claim=larger counts than 1,000, whose terms follow the same rule.
    """
    for checked in range(1, 41):
        for p in range(1, 100):
            term = (100 - p) ** checked
            for i in range(checked):
                term, left = divmod(term * (checked - i) * p, (i + 1) * (100 - p))
                made = comb(checked, i + 1) * p ** (i + 1)
                assert left == 0
                assert term == made * (100 - p) ** (checked - i - 1)
    # The equal case is among them: 1 checked and none wrong, where at p = 95
    # the two sides are 20 x 5 and 100.
    assert as_it_was(1, 0) == 95
    for checked in range(1, 81):
        for wrong in range(checked + 1):
            assert most_in_100(checked, wrong) == as_it_was(checked, wrong), (
                checked,
                wrong,
            )
    for checked in (100, 137, 250, 500, 1_000):
        for wrong in {0, 1, 7, checked // 10, checked // 2, checked - 1, checked}:
            assert most_in_100(checked, wrong) == as_it_was(checked, wrong), (
                checked,
                wrong,
            )


def test_it_moves_the_right_way() -> None:
    """protects=one more wrong never makes an agent look better, and one
    more right never worse; fails_when=the bound falls with a wrong added or
    rises with a right added; no_claim=how far it moves."""
    for checked in range(1, 121):
        for wrong in range(checked + 1):
            here = most_in_100(checked, wrong)
            one_more_wrong = most_in_100(checked + 1, wrong + 1)
            one_more_right = most_in_100(checked + 1, wrong)
            assert here is not None
            assert one_more_wrong is not None and one_more_right is not None
            assert one_more_wrong >= here, (checked, wrong)
            assert one_more_right <= here, (checked, wrong)


def test_the_ends() -> None:
    """protects=nothing checked says nothing, the equal case turns on no rounding,
    and a long record answers;
    fails_when=no check gives a number, all wrong gives less than 100, a
    count that cannot be is answered, or 10,000 checks are not;
    no_claim=how long the reading of a page takes."""
    assert most_in_100(0, 0) is None
    assert most_in_100(7, 7) == 100
    # The two sides are equal here, 20 x 5 and 100, and the rule allows it.
    assert most_in_100(1, 0) == 95
    large = most_in_100(10_000, 100)
    # One in 100 was wrong: the bound is above that, and not far above.
    assert large == 2
    # And one of a record that is as long and as poor as any.
    assert most_in_100(10_000, 5_000) == 51
    for checked, wrong in ((3, 4), (0, 1), (5, -1)):
        with pytest.raises(ValueError):
            most_in_100(checked, wrong)


def test_no_floating_point() -> None:
    """protects=the sentence "fewer than p in 100" is true as written;
    fails_when=the file holds a float, a true division or any
    import; no_claim=what a caller does with the number."""
    tree = ast.parse(Path(bound.__file__).read_text(encoding="utf-8"))
    imported = []
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant):
            assert not isinstance(node.value, float | complex), node.lineno
        if isinstance(node, ast.BinOp | ast.AugAssign):
            assert not isinstance(node.op, ast.Div), node.lineno
        if isinstance(node, ast.Import):
            imported += [alias.name for alias in node.names]
        if isinstance(node, ast.ImportFrom):
            imported += [f"{node.module}.{alias.name}" for alias in node.names]
        if isinstance(node, ast.Name):
            names.add(node.id)
    assert imported == []
    # The walk saw the file's own names, so it did not walk nothing.
    assert {"term", "checked", "wrong"} <= names
    assert not names & {"float", "round", "pow", "divmod"}
