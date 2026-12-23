"""What a count of checks proves (docs/specs/a1-agent-track-record.md, "What
counts").

It is the exact one-sided 95% bound on a share, rounded up to a whole
number in 100, in whole numbers alone: no floating point stands here, so
the number is the same everywhere and nothing is rounded the wrong way. It
is never shown without the count it comes from.
"""


def most_in_100(checked: int, wrong: int) -> int | None:
    """The smallest whole number p, of 1 to 99, for which an agent wrong p
    times in 100 would do this well, or better, no more than 1 time in 20;
    100 where there is none; and None with nothing checked.

    "This well, or better" is `wrong` or fewer wrong of `checked`. Its
    chance falls as p rises, so the smallest p is found by halving."""
    if not 0 <= wrong <= checked:
        raise ValueError("wrong must be from 0 to checked")
    if checked == 0:
        return None

    whole: int = 100**checked

    def rules_out(p: int) -> bool:
        # The chance of exactly i wrong is C(checked, i) x p^i x
        # (100 - p)^(checked - i), over `whole`. Each term is carried from
        # the last, since powers and binomials made anew for each take half
        # a minute for a long, poor record. The division is exact: term i
        # times (checked - i) x p is term i + 1 times (i + 1) x (100 - p),
        # because C(checked, i) x (checked - i) = C(checked, i + 1) x (i + 1),
        # and term i + 1 is a whole number for every i below `checked`.
        # 100 - p is never 0: p is at most 99 here.
        term: int = (100 - p) ** checked
        done_as_well = term
        for i in range(wrong):
            term = term * (checked - i) * p // ((i + 1) * (100 - p))
            done_as_well += term
        return 20 * done_as_well <= whole

    low, high = 1, 100
    while low < high:
        middle = (low + high) // 2
        if rules_out(middle):
            high = middle
        else:
            low = middle + 1
    return low
