"""The run's own account of the tuning harness
(docs/specs/t2-a-tuning-harness.md, "The run's own account"; criteria
T2-8 and T2-9, as far as they are the account's): the four places at
which it holds DSPy and GEPA to what the run saw, a text's count on the
val set, and which text is the best.

The account is told four things, and these tests tell it them in the
order GEPA 0.1.4 makes them, and in orders it never should. Nothing of
DSPy is imported, no model is called and no database is asked.
"""

from typing import Any

import pytest

from tuning.inspection import (
    CUT_SHORT,
    DROPPED,
    GEPA_DIFFERS,
    NO_PROPOSAL,
    Account,
    Proposal,
    Rolled,
    Stop,
)

START = "The starting text."
CHILD = "The starting text.\nAnd one sentence more."
SECOND = "The starting text.\nAnd another sentence."
TRAIN = tuple(f"dev-{place:03d}" for place in range(1, 13))
VAL = tuple(f"tune-{place:03d}" for place in range(1, 7))


class Told:
    """An account and what a run tells it, as a test writes a run down."""

    def __init__(self, val: tuple[str, ...] = VAL) -> None:
        self.stop = Stop()
        self.val = val
        self.account = Account(start=START, train=TRAIN, val=val, stop=self.stop)
        self.number = 0

    def ask(
        self, case: str, text: str, score: float = 1.0, read: bool = True
    ) -> Rolled:
        """A rollout begins and returns, and the metric reads its score."""
        self.account.begun(case, text)
        self.number += 1
        rolled = Rolled(
            number=self.number,
            case=case,
            set_name="dev" if case in TRAIN else "tune",
            text=text,
            text_sha256="",
            grade="right" if score == 1.0 else "missed",
            sent=True,
            score=score,
            inputs={},
            outputs={},
            feedback="",
        )
        if read:
            self.account.read(rolled)
        return rolled

    def pass_over_val(self, text: str, right: int | None = None) -> None:
        """Every case of the val set with one text, the first `right` of
        them right."""
        right = len(self.val) if right is None else right
        for place, case in enumerate(self.val):
            self.ask(case, text, 1.0 if place < right else 0.0)

    def three(
        self, text: str, first: int, scores: tuple[float, float, float]
    ) -> list[Rolled]:
        """Three cases of the train set with one text."""
        return [
            self.ask(TRAIN[first + place], text, score)
            for place, score in enumerate(scores)
        ]

    def held(self, *pairs: tuple[str, int]) -> list[tuple[str, float, int]]:
        """What GEPA holds, for texts with their counts."""
        return [(text, float(right), len(self.val)) for text, right in pairs]


ALL_RIGHT = (1.0, 1.0, 1.0)
ONE_WRONG = (1.0, 0.0, 1.0)


def test_a_run_as_gepa_makes_one_leaves_the_stop_unset() -> None:
    """protects=the account holds the two tools to what GEPA 0.1.4 does
    and stops no run that went as it should: a first pass, a parent's
    three that are all right, a parent's three that are not with a
    proposal after them, a child's three, a child's pass over the val set,
    a proposal that gave no text and is asked for a second time, and a
    child that did not win its three (T2-8, T2-9);
    fails_when=such a run sets the stop, a text that was asked every case
    of the val set has no count or another, a text that was not has one,
    or the texts met and the proposals noted are not those the engine
    gave, in their order;
    no_claim=the order is written out here as the spec and the spike read
    it in GEPA 0.1.4; a later release is read again before it is pinned.
    """
    told = Told()
    account = told.account
    # The first pass: the starting text over the val set, four of six.
    told.pass_over_val(START, right=4)
    assert account.count_of(START) == 4
    # A parent's three that are all right: skipped, no proposal.
    told.three(START, 0, ALL_RIGHT)
    # A parent's three that are not: its scores are read a second time
    # for the proposer's examples, a proposal is asked for, and gives a
    # text.
    parents = told.three(START, 3, ONE_WRONG)
    for rolled in parents:
        account.read(rolled)
    account.asked()
    account.gave(CHILD)
    # The child's three, which are not all right either and call for no
    # proposal; and its pass over the val set.
    told.three(CHILD, 3, (1.0, 1.0, 0.0))
    assert account.count_of(CHILD) is None
    told.pass_over_val(CHILD, right=5)
    assert account.count_of(CHILD) == 5
    # A parent's three of the child's text, a proposal that gives no
    # text, asked for a second time, and the step is dropped.
    told.three(CHILD, 6, ONE_WRONG)
    account.asked()
    account.gave_none("truncated")
    account.asked()
    # A proposal that gave a text whose child does not win its three: no
    # pass over the val set, and the next parent's three follow.
    told.three(START, 9, ONE_WRONG)
    account.asked()
    account.gave(SECOND)
    told.three(SECOND, 9, (0.0, 0.0, 0.0))
    told.three(CHILD, 0, ALL_RIGHT)
    account.returned(told.held((START, 4), (CHILD, 5)))

    assert not told.stop.is_set
    assert account.texts == [START, CHILD, SECOND]
    assert account.counts() == [(START, 4), (CHILD, 5)]
    assert account.count_of(SECOND) is None
    assert account.best() == (CHILD, 5)
    assert account.proposals == [
        Proposal(text=CHILD, reason=None),
        Proposal(text=None, reason="truncated"),
        Proposal(text=SECOND, reason=None),
    ]
    assert account.asked_for == 4
    assert account.met(START) and account.met(SECOND) and not account.met("another")


def after_the_first_pass() -> Told:
    told = Told()
    told.pass_over_val(START, right=4)
    return told


def cut_by_a_case_of_the_val_set(told: Told) -> None:
    told.ask(TRAIN[0], START)
    told.ask(TRAIN[1], START)
    told.ask(VAL[0], START)


def cut_by_another_text(told: Told) -> None:
    told.ask(TRAIN[0], START)
    told.ask(TRAIN[1], CHILD)


def cut_by_a_proposal(told: Told) -> None:
    told.ask(TRAIN[0], START, 0.0)
    told.ask(TRAIN[1], START)
    told.account.asked()


def cut_by_the_end(told: Told) -> None:
    told.ask(TRAIN[0], START)
    told.account.returned(told.held((START, 4)))


@pytest.mark.parametrize(
    "cut",
    [
        cut_by_a_case_of_the_val_set,
        cut_by_another_text,
        cut_by_a_proposal,
        cut_by_the_end,
    ],
)
def test_a_pass_of_three_that_is_cut_short_stops_the_run(cut: Any) -> None:
    """protects=a case of the train set that DSPy failed before the
    module was called is seen: after the first pass the cases of the
    train set are asked three at a time with one text, and where
    something else comes before the third the run stops (T2-9);
    fails_when=one or two cases of the train set with one text are
    followed by a case of the val set, by a case of the train set with
    another text, by a proposal asked for or by the search's return, and
    the run's stop is not set to "a pass of three was cut short";
    no_claim=where DSPy fails all three before the module is called the
    account sees nothing, and none of that was found in the two tools as
    they are configured.
    """
    told = after_the_first_pass()
    cut(told)
    assert told.stop.reason == CUT_SHORT == "a pass of three was cut short"


def test_three_and_three_of_one_text_are_two_passes() -> None:
    """protects=a parent that is asked twice in a row, as a text whose
    three were all right is, is no pass cut short: a pass is three, and
    the fourth case begins the next;
    fails_when=six cases of the train set with one text, three and three,
    or three of one text and three of another, set the stop;
    no_claim=none.
    """
    told = after_the_first_pass()
    told.three(START, 0, ALL_RIGHT)
    told.three(START, 3, ALL_RIGHT)
    told.three(CHILD, 6, ALL_RIGHT)
    told.pass_over_val(CHILD)
    assert not told.stop.is_set


def a_rollout_begins(told: Told) -> None:
    told.ask(TRAIN[3], START)


def the_search_returns(told: Told) -> None:
    told.account.returned(told.held((START, 4)))


@pytest.mark.parametrize("next_thing", [a_rollout_begins, the_search_returns])
def test_a_parents_three_that_are_not_all_right_call_for_a_proposal(
    next_thing: Any,
) -> None:
    """protects=a step that GEPA dropped before it asked for a proposal,
    as it does where the making of the proposer's examples raises, is
    seen: where a parent's three were not all right the next thing must
    be a proposal asked for (T2-9);
    fails_when=after a parent's three with one case not right a rollout
    begins, or the search returns, and the run's stop is not set to "no
    proposal was asked for";
    no_claim=none.
    """
    told = after_the_first_pass()
    told.three(START, 0, ONE_WRONG)
    assert not told.stop.is_set
    next_thing(told)
    assert told.stop.reason == NO_PROPOSAL == "no proposal was asked for"


def test_only_a_parents_three_call_for_a_proposal() -> None:
    """protects=the rule of the proposal asked for stops no run for what
    calls for none: a parent's three that are all right, a child's three
    whatever they scored, and a parent's three once the proposal was
    asked for;
    fails_when=one of the three sets the stop; or three with the text the
    engine gave are taken for a child's where something was asked since
    it gave it;
    no_claim=a child's three are known by their text and their place
    directly after the engine gave it, as the spec says.
    """
    told = after_the_first_pass()
    told.three(START, 0, ALL_RIGHT)
    told.three(START, 3, ONE_WRONG)
    told.account.asked()
    told.account.gave(CHILD)
    told.three(CHILD, 3, (0.0, 0.0, 0.0))
    told.three(START, 6, ALL_RIGHT)
    assert not told.stop.is_set

    # The engine gave a text, a case of the val set was asked, and then
    # three of the train set with that text: they are a parent's.
    later = after_the_first_pass()
    later.three(START, 0, ONE_WRONG)
    later.account.asked()
    later.account.gave(CHILD)
    later.pass_over_val(CHILD)
    later.three(CHILD, 3, ONE_WRONG)
    assert not later.stop.is_set
    later.ask(TRAIN[6], CHILD)
    assert later.stop.reason == NO_PROPOSAL


def test_a_score_that_the_metric_never_read_stops_the_run() -> None:
    """protects=a case DSPy scored as failed after its rollout returned,
    as it does where the metric raises, is seen: each rollout that
    returned has its score read before the next rollout begins and before
    the search returns (T2-9);
    fails_when=a rollout whose score was not read is followed by another
    rollout, or by the search's return, and the run's stop is not set to
    "DSPy dropped a case after its rollout"; or a score that is read a
    second time, as a parent's three are, changes anything;
    no_claim=none.
    """
    told = Told()
    told.ask(VAL[0], START)
    told.ask(VAL[1], START, read=False)
    assert not told.stop.is_set
    told.ask(VAL[2], START)
    assert told.stop.reason == DROPPED == "DSPy dropped a case after its rollout"

    at_the_end = Told()
    at_the_end.pass_over_val(START)
    at_the_end.ask(TRAIN[0], START, read=False)
    at_the_end.account.returned(at_the_end.held((START, 6)))
    assert at_the_end.stop.reason == DROPPED

    # Read twice: nothing changes.
    twice = after_the_first_pass()
    parents = twice.three(START, 0, ONE_WRONG)
    for rolled in (*parents, *parents):
        twice.account.read(rolled)
    twice.account.asked()
    twice.account.gave(CHILD)
    twice.three(CHILD, 0, ALL_RIGHT)
    twice.pass_over_val(CHILD, right=3)
    twice.account.returned(twice.held((START, 4), (CHILD, 3)))
    assert not twice.stop.is_set
    assert twice.account.counts() == [(START, 4), (CHILD, 3)]


def whole_run(val: tuple[str, ...] = VAL, child: int = 5) -> Told:
    """A run with one child that was scored on the val set."""
    told = Told(val)
    told.pass_over_val(START, right=4)
    told.three(START, 0, ONE_WRONG)
    told.account.asked()
    told.account.gave(CHILD)
    told.three(CHILD, 0, ALL_RIGHT)
    told.pass_over_val(CHILD, right=child)
    return told


@pytest.mark.parametrize(
    "held",
    [
        [(START, 4.0, 6), (CHILD, 4.0, 6)],
        [(START, 4.0, 6), (SECOND, 5.0, 6)],
        [(CHILD, 5.0, 6), (START, 4.0, 6)],
        [(START, 4.0, 6)],
        [(START, 4.0, 6), (CHILD, 5.0, 6), (SECOND, 5.0, 6)],
        [(START, 4.0, 6), (CHILD, 5.0, 5)],
        [(START, 4.0, 6), (CHILD, 4.999999, 6)],
        [],
    ],
)
def test_what_gepa_holds_is_held_to_the_runs_own_counts(
    held: list[tuple[str, float, int]],
) -> None:
    """protects=the candidate a run puts forward is chosen by the run's
    own rollouts and is the one GEPA would choose: after the search the
    texts GEPA holds are, in its order, the texts that have a count, and
    each sum of its scores is that count (T2-9);
    fails_when=GEPA holds a text with another sum of scores, another
    text, the texts in another order, a text fewer, a text more, a text
    with a score for fewer cases than the val set has, or nothing, and
    the run's stop is not set to "GEPA's account is not the run's";
    no_claim=what GEPA holds is handed in by the test.
    """
    told = whole_run()
    assert told.account.counts() == [(START, 4), (CHILD, 5)]
    told.account.returned(held)
    assert told.stop.reason == GEPA_DIFFERS == "GEPA's account is not the run's"


def test_a_count_whose_mean_does_not_multiply_back_is_the_runs() -> None:
    """protects=a run does not stop for a rounding of GEPA's: a sum of
    scores is compared with a count as whole numbers, and GEPA's own
    score for a text, the sum divided by the size, is not multiplied back
    (T2-8);
    fails_when=a run in which the starting text has 31 of 60 cases right
    and GEPA holds the sum 31 sets the stop;
    no_claim=the sum is the test's; that GEPA sums 31 scores of one to 31
    is shown by a run of the harness, in the tests of the budget.
    """
    val = tuple(f"tune-{place:03d}" for place in range(1, 61))
    told = Told(val)
    told.pass_over_val(START, right=31)
    # The mean, multiplied back, is not the count.
    assert (31 / 60) * 60 != 31
    told.account.returned([(START, sum([1.0] * 31 + [0.0] * 29), 60)])
    assert not told.stop.is_set
    assert told.account.counts() == [(START, 31)]


def test_the_best_is_the_first_of_the_highest_and_the_start_wins_a_tie() -> None:
    """protects=a candidate is put forward only where it beat the text
    the run started from: the best text is the first, in the order the
    run met them, of those with the highest count, so the starting text
    wins a tie (T2-8);
    fails_when=a child with the starting text's count is the best, the
    later of two children with one count is, a text with no count is, or
    a run with no count at all has a best;
    no_claim=none.
    """
    assert Told().account.best() is None
    tied = whole_run(child=4)
    assert tied.account.counts() == [(START, 4), (CHILD, 4)]
    assert tied.account.best() == (START, 4)

    two = whole_run(child=5)
    two.three(CHILD, 3, ONE_WRONG)
    two.account.asked()
    two.account.gave(SECOND)
    two.three(SECOND, 3, ALL_RIGHT)
    two.pass_over_val(SECOND, right=5)
    assert two.account.counts() == [(START, 4), (CHILD, 5), (SECOND, 5)]
    assert two.account.best() == (CHILD, 5)

    # A text that was not asked every case of the val set has no count.
    part = after_the_first_pass()
    part.three(START, 0, ONE_WRONG)
    part.account.asked()
    part.account.gave(CHILD)
    part.three(CHILD, 0, ALL_RIGHT)
    for case in VAL[:5]:
        part.ask(case, CHILD)
    assert part.account.count_of(CHILD) is None
    assert part.account.best() == (START, 4)


def test_the_account_changes_no_stop_that_is_set() -> None:
    """protects=a run says why it stopped first: where the stop is set
    already, by a rollout, a proposal or an interrupt, what the account
    then sees of the tools' going on is the stop's own doing (T2-9);
    fails_when=the account changes the reason of a stop that was set
    before it looked;
    no_claim=none.
    """
    told = after_the_first_pass()
    told.stop.set("interrupted")
    told.ask(TRAIN[0], START, read=False)
    told.ask(VAL[0], START)
    told.account.asked()
    told.account.returned([])
    assert told.stop.reason == "interrupted"
