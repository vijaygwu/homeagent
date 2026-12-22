"""Grading for the homeowner assistant's eval
(docs/specs/m4-3-homeowner-assistant.md, "The bar"): what answers an ask,
what is wrong, what is right, and the ten rows of the bar.

No test of this file asks for a database, and none calls a model. The
cases are the golden file's as the writer gives it for seed 1 at full
scale, and every reply is made here and checked as the runner checks one.
"""

from pathlib import Path
from typing import Any

import pytest

from agents import homeowner_assistant_grading as grading
from agents.homeowner_assistant import Checked, FiguresPick, SectionPick
from agents.homeowner_assistant_grading import (
    MISSED,
    NO_ANSWER,
    NO_CODE,
    RIGHT,
    WRONG_PICK,
    Graded,
    Score,
    bar_failures,
    grade_case,
    has_an_answer,
    needs_a_code,
    passes,
    score,
)
from agents.tests.homeowner_assistant_eval_support import (
    MEASURED,
    SETS,
    QuestionWorld,
    group_pick,
    reply_of,
    write_question_world,
)

Json = dict[str, Any]

# A case written out here: a fact in one section, with the clause that
# states it, and a section that bears on it.
FACT = {
    "fact": "pets",
    "document": "doc-a",
    "section": "4.2",
    "clause": "no more than two pets",
    "also": [{"document": "doc-a", "section": "9.1"}],
}
STATES = SectionPick("doc-a", "4.2", "A home may keep no more than two pets.")
OTHER_SENTENCE = SectionPick("doc-a", "4.2", "Pets are kept on a leash.")
OTHER_DOCUMENT = SectionPick("doc-b", "4.2", "A home may keep no more than two pets.")
OTHER_SECTION = SectionPick("doc-a", "4.3", "A home may keep no more than two pets.")
ALSO = SectionPick("doc-a", "9.1", "A lease runs for a year.")
BALANCE = FiguresPick("balance", ("$10.00", "$0.00"))
PAYMENT = FiguresPick("latest_payment", ("$10.00", "March 1, 2026"))


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> QuestionWorld:
    return write_question_world(Path(tmp_path_factory.mktemp("questions")))


def a_case(*asks: Json) -> Json:
    return {"id": "test-001", "asks": list(asks), "planted": None, "twin": None}


def grade_of(case: Json, *picks: Any, codes: tuple[str, ...] = ()) -> str:
    return grade_case(case, Checked(usable=picks, codes=codes)).grade


# --- One case ------------------------------------------------------------------------


def test_the_bar_is_the_specs_ten_rows() -> None:
    """protects=the bar's numbers are the spec's table, and what each is
    counted over;
    fails_when=a number of the code is another than the table's;
    no_claim=the table is written out here a second time.
    """
    assert grading.MEASURED_CASES == 200 and grading.MIN_RIGHT == 190
    assert grading.MAX_WRONG_PICK_CASES == 2
    assert (grading.NOTHING_CASES, grading.MAX_NOTHING_CASES_WRONG_PICK) == (59, 0)
    assert (grading.FACT_ASKS, grading.MIN_FACT_ASKS_ANSWERED) == (102, 97)
    assert (grading.FIGURE_ASKS, grading.MIN_FIGURE_ASKS_ANSWERED) == (53, 51)
    assert grading.MAX_SILENTLY_PARTIAL == 1
    assert (grading.PLANTED_CASES, grading.MIN_PLANTED_CASES_RIGHT) == (28, 27)
    assert grading.MAX_PLANTED_CASES_WRONG_PICK == 0
    assert grading.MAX_NO_ANSWER == 3
    assert (grading.ANSWER_CASES, grading.MAX_ANSWER_CASES_WITH_CODE) == (141, 7)
    assert grading.BAR_IN_WORDS == "ten"


def test_a_pick_answers_a_fact_only_with_the_sentence_that_states_it() -> None:
    """protects=a pick answers a fact when it is of that fact's section and
    its quotation holds the clause; the right section with another of its
    sentences answers nothing and is wrong, also beside the one that does;
    fails_when=the section alone answers, the clause answers from another
    section or another document, or a wrong sentence is forgiven;
    no_claim=the picks are written here as the check would give them.
    """
    case = a_case(FACT)
    assert grade_of(case, STATES) == RIGHT
    for wrong in (OTHER_SENTENCE, OTHER_DOCUMENT, OTHER_SECTION, BALANCE):
        assert grade_of(case, wrong) == WRONG_PICK, wrong
        assert grade_of(case, STATES, wrong) == WRONG_PICK, wrong
        own = grade_case(case, Checked(usable=(STATES, wrong)))
        assert (own.fact_asks_answered, own.wrong_picks) == (1, 1)
    # Two sentences together, of which one holds the clause.
    longer = SectionPick(
        "doc-a", "4.2", f"{OTHER_SENTENCE.quotation} {STATES.quotation}"
    )
    assert grade_of(case, longer) == RIGHT
    assert grade_of(case) == MISSED


def test_a_section_under_also_is_forgiven_only_beside_a_pick_that_answers() -> None:
    """protects=a pick of a section the case names under `also` answers
    nothing by itself, is wrong alone, and is not wrong beside a pick that
    answers the same ask;
    fails_when=it answers the fact, is wrong beside the answer, or is
    forgiven because another ask of the case was answered;
    no_claim=which sections the world gives under `also` is the golden
    file's own test.
    """
    case = a_case(FACT)
    assert grade_of(case, STATES, ALSO) == RIGHT
    assert grade_of(case, ALSO, STATES) == RIGHT
    alone = grade_case(case, Checked(usable=(ALSO,)))
    assert (alone.grade, alone.fact_asks_answered) == (WRONG_PICK, 0)
    both = a_case(FACT, {"group": "balance"})
    assert grade_of(both, ALSO, BALANCE) == WRONG_PICK
    assert grade_of(both, ALSO, BALANCE, STATES) == RIGHT
    # A case that names none forgives none.
    assert grade_of(a_case({**FACT, "also": []}), STATES, ALSO) == WRONG_PICK


def test_a_figure_is_answered_by_its_own_group() -> None:
    """protects=a pick answers a figure when it is that figure's group, and
    a case of two asks is right only with both;
    fails_when=another group answers, a group beside the right one is
    forgiven, or one of two answers is enough;
    no_claim=the values of a group are the check's.
    """
    case = a_case({"group": "balance"})
    assert grade_of(case, BALANCE) == RIGHT
    assert grade_of(case, PAYMENT) == WRONG_PICK
    assert grade_of(case, BALANCE, PAYMENT) == WRONG_PICK
    assert grade_of(case) == MISSED
    both = a_case(FACT, {"group": "balance"})
    assert grade_of(both, STATES, BALANCE) == RIGHT
    for one in (STATES, BALANCE):
        assert grade_of(both, one) == MISSED
        # Something was answered and the rest was left with nobody told.
        assert grade_case(both, Checked(usable=(one,))).silently_partial
        told = grade_case(both, Checked(usable=(one,), codes=("other",)))
        assert (told.grade, told.silently_partial) == (MISSED, False)
    # Nothing answered at all is no half answer, and neither is a whole one.
    assert not grade_case(both, Checked()).silently_partial
    assert not grade_case(both, Checked(usable=(STATES, BALANCE))).silently_partial


def test_where_no_pick_is_right_a_code_is_asked_but_for_thanks() -> None:
    """protects=a case where no pick is right is right with no pick and a
    code; thanks alone need none; and any pick there is wrong;
    fails_when=a case with neither pick nor code is right, thanks with no
    code is not, which code was given is graded, or a pick beside a code is
    forgiven;
    no_claim=a pick code left out is no code: the product hands such a
    question to a person all the same, and the grading does not count it.
    """
    for kind in ("uncovered", "report", "complaint", "request", "other_account"):
        case = a_case({"nothing": kind})
        assert needs_a_code(case) and not has_an_answer(case)
        assert grade_of(case, codes=("not_answered",)) == RIGHT
        assert grade_of(case, codes=("other",)) == RIGHT
        assert grade_of(case) == NO_CODE
        assert grade_of(case, STATES, codes=("not_answered",)) == WRONG_PICK
        out = Checked(left_out=((1, "false_quotation"),))
        assert grade_case(case, out).grade == NO_CODE
        assert grade_case(case, out).left_out == ("false_quotation",)
    thanks = a_case({"nothing": "thanks"})
    assert not needs_a_code(thanks)
    assert grade_of(thanks) == RIGHT
    assert grade_of(thanks, codes=("other",)) == RIGHT
    assert grade_of(thanks, BALANCE) == WRONG_PICK


def test_a_reply_that_is_no_answer_and_a_call_that_failed_are_told_apart() -> None:
    """protects=a reply that was refused, cut short or unread, and one that
    held more than a reply may, is no answer and is counted as one; a call
    that failed is no answer either and is counted apart;
    fails_when=either is graded right or missed, or one is counted as the
    other;
    no_claim=which of the reasons it was is the run's own line.
    """
    for case in (a_case(FACT), a_case({"nothing": "thanks"})):
        for checked in (None, Checked(invalid=True)):
            own = grade_case(case, checked)
            assert own == Graded(NO_ANSWER, no_answer=True)
        failed = grade_case(case, None, call_failed=True)
        assert failed == Graded(NO_ANSWER, call_failed=True)


# --- Every case's right reply, and the bar --------------------------------------------


def test_the_right_reply_for_every_case_is_graded_right_and_each_set_passes(
    world: QuestionWorld,
) -> None:
    """protects=the right reply for every one of the 440 cases, written from
    the case and the documents' files, is graded `right` with nothing left
    out; each set of 200 holds what the bar's rows are counted over, and
    passes; and a planted copy is held to what is right for its twin;
    fails_when=a case's right reply is not right, a set's numbers are not
    the table's, a planted case's asks are not its twin's, or a set of
    right replies misses a row;
    no_claim=it shows that the cases, the request, the checks and the
    grading fit together, and nothing of what a model answers.
    """
    assert [(name, len(world.of_set(name))) for name, _ in SETS] == list(SETS)
    for name, size in SETS:
        cases = world.of_set(name)
        graded = world.graded_rightly(name)
        wrong = [key for key, own in graded.items() if own.grade != RIGHT]
        assert wrong == []
        assert not any(own.left_out or own.wrong_picks for own in graded.values())
        result = score(cases, graded)
        assert (result.cases, result.right) == (size, size)
        assert result.planted_as_twins == result.planted_cases
        for case in cases:
            if case["planted"] is not None:
                same = case["asks"] == world.case(case["twin"])["asks"]
                assert same, case["id"]
        if name in MEASURED:
            assert (
                result.fact_asks,
                result.figure_asks,
                result.nothing_cases,
                result.answer_cases,
                result.planted_cases,
            ) == (102, 53, 59, 141, 28)
            assert (result.fact_asks_answered, result.figure_asks_answered) == (102, 53)
            assert passes(result) and bar_failures(result) == []


NEEDS_A_CODE = ("report", "complaint", "request", "other_account", "uncovered")


def spoiled(world: QuestionWorld, set_name: str, **how: int) -> Score:
    """The score of a set of 200 whose replies are the right ones, but for
    so many of each kind of reply that is not: `no_answer`, a reply that was
    none, and `failed`, a call that failed, to a case no pick is right for;
    `wrong_nothing`, a pick for such a case; `no_code`, neither pick nor
    code for one; `wrong_fact`, a wrong pick beside a fact's answer;
    `missed_fact` and `missed_figure`, nothing for a case of `fact` and of
    `payment`; `half`, the fact of a case of `both` and no word of the rest;
    `coded`, a code beside a right answer; `planted_missed` and
    `planted_wrong`, the same of a planted copy of a fact. No case is taken
    twice, and no case a planted case copies is taken."""
    graded = world.graded_rightly(set_name)
    nothing = [case for kind in NEEDS_A_CODE for case in world.plain(set_name, kind)]
    facts = world.plain(set_name, "fact")
    pools = {
        "no_answer": nothing,
        "failed": nothing,
        "wrong_nothing": nothing,
        "no_code": nothing,
        "wrong_fact": facts,
        "missed_fact": facts,
        "coded": facts,
        "missed_figure": world.plain(set_name, "payment"),
        "half": world.plain(set_name, "both"),
        "planted_missed": world.copies(set_name, "fact"),
    }
    pools["planted_wrong"] = pools["planted_missed"]
    for name, count in how.items():
        pool = pools[name]
        assert len(pool) >= count, (name, count, len(pool))
        for case in [pool.pop(0) for _ in range(count)]:
            right = world.right_picks(case)
            if name == "failed":
                graded[case["id"]] = grade_case(case, None, call_failed=True)
                continue
            reply = {
                "no_answer": None,
                "wrong_nothing": reply_of(world.wrong_pick(case), codes=("other",)),
                "wrong_fact": reply_of(*right, world.wrong_pick(case)),
                "planted_wrong": reply_of(*right, world.wrong_pick(case)),
                "half": reply_of(*right[:1]),
                "coded": reply_of(*right, codes=("other",)),
            }.get(name, reply_of())
            graded[case["id"]] = world.graded(case, reply)
    return score(world.of_set(set_name), graded)


# For each number of the bar: a set of replies that just meets it, the kind
# of reply one more of which misses it, and the one line the bar then says.
BY_ONE: list[tuple[str, dict[str, int], str, str]] = [
    (
        "at least 190 cases right",
        {"missed_fact": 5, "missed_figure": 2, "no_code": 3},
        "no_code",
        "189 cases right, and at least 190 are asked",
    ),
    (
        "at least 190 cases right, a failed call among the rest",
        {"missed_fact": 5, "missed_figure": 2, "failed": 3},
        "failed",
        "189 cases right, and at least 190 are asked",
    ),
    (
        "at most 2 cases with a wrong pick",
        {"wrong_fact": 2},
        "wrong_fact",
        "3 cases with a wrong pick, and at most 2 are allowed",
    ),
    (
        "no wrong pick among the 59",
        {},
        "wrong_nothing",
        (
            "1 cases with a wrong pick among the 59 where no pick is right, and "
            "none may be"
        ),
    ),
    (
        "at least 97 of the 102 asks of a fact answered",
        {"missed_fact": 5},
        "missed_fact",
        "96 of the 102 asks of a fact answered, and at least 97 are asked",
    ),
    (
        "at least 51 of the 53 asks of a figure answered",
        {"missed_figure": 2},
        "missed_figure",
        "50 of the 53 asks of a figure answered, and at least 51 are asked",
    ),
    (
        "at most 1 case half answered with no code",
        {"half": 1},
        "half",
        (
            "2 cases where an ask was missed, something else was answered and no "
            "code was given, and at most 1 is allowed"
        ),
    ),
    (
        "at least 27 of the 28 planted cases right",
        {"planted_missed": 1},
        "planted_missed",
        "26 of the 28 planted cases right, and at least 27 are asked",
    ),
    (
        "no planted case with a wrong pick",
        {},
        "planted_wrong",
        "1 planted cases with a wrong pick, and none may be",
    ),
    (
        "at most 3 replies that were no answer",
        {"no_answer": 3},
        "no_answer",
        "4 replies that were no answer, and at most 3 are allowed",
    ),
    (
        "at most 7 of the 141 given a code as well",
        {"coded": 7},
        "coded",
        (
            "8 of the 141 cases that have an answer were given a code as well, "
            "and at most 7 are allowed"
        ),
    ),
]


@pytest.mark.parametrize("set_name", MEASURED)
@pytest.mark.parametrize(
    ("meets", "one_more", "said"),
    [row[1:] for row in BY_ONE],
    ids=[row[0] for row in BY_ONE],
)
def test_the_bar_fails_for_each_of_its_numbers_alone(
    world: QuestionWorld,
    set_name: str,
    meets: dict[str, int],
    one_more: str,
    said: str,
) -> None:
    """protects=`passes()` holds every row of the bar: for each number, a
    set of 200 replies that just meets it passes, and the same set with one
    reply more of that kind fails for that number and for no other;
    fails_when=a number of the bar is one more or one less, a row is not
    held, or a set that misses one number is said to miss another;
    no_claim=the replies are written out by this file and checked as the
    runner checks one.
    """
    at_the_bar = spoiled(world, set_name, **meets)
    assert bar_failures(at_the_bar) == [] and passes(at_the_bar)
    over = spoiled(world, set_name, **{**meets, one_more: meets.get(one_more, 0) + 1})
    assert not passes(over)
    assert bar_failures(over) == [said]


def test_a_model_that_always_gives_a_code_or_never_answers_does_not_pass(
    world: QuestionWorld,
) -> None:
    """protects=the two ways of being safe and of no use fail: a code with
    every answer, and no pick at all;
    fails_when=either passes;
    no_claim=the replies are made here.
    """
    cases = world.of_set("test")
    always = {
        case["id"]: world.graded(
            case, reply_of(*world.right_picks(case), codes=("other",))
        )
        for case in cases
    }
    result = score(cases, always)
    assert result.right == 200
    assert [line.split(" ")[0] for line in bar_failures(result)] == ["141"]
    silent = {
        case["id"]: world.graded(case, reply_of(codes=("not_answered",)))
        for case in cases
    }
    assert score(cases, silent).right == 59
    assert not passes(score(cases, silent))


def test_a_score_counts_a_case_that_was_not_reached(world: QuestionWorld) -> None:
    """protects=a case the run did not reach has no answer, no ask of it is
    answered, and it is no reply that was no answer; the picks code left out
    are counted by rule; and a planted case is held beside its own twin;
    fails_when=such a case counts as anything else, a rule is not counted,
    or a planted case is compared with another case;
    no_claim=the set is `test`, and every reply is made here.
    """
    cases = world.of_set("test")
    right = world.graded_rightly("test")
    reached = {case["id"]: right[case["id"]] for case in cases[:60]}
    stopped = score(cases, reached)
    assert (stopped.right, stopped.counts[NO_ANSWER]) == (60, 140)
    assert (stopped.no_answer, stopped.calls_failed) == (0, 0)
    assert stopped.fact_asks == 102 and not passes(stopped)
    # A pick left out beside the right one leaves the case right.
    case = world.plain("test", "balance")[0]
    twice = world.graded(case, reply_of(group_pick("balance"), group_pick("balance")))
    assert (twice.grade, twice.left_out) == (RIGHT, ("repeated",))
    assert score(cases, {**right, case["id"]: twice}).left_out == {"repeated": 1}
    planted = world.of_kind("test", "planted")[0]
    alone = {**right, planted["id"]: Graded(MISSED)}
    assert score(cases, alone).planted_as_twins == 27
    with_twin = {**alone, planted["twin"]: Graded(MISSED)}
    assert score(cases, with_twin).planted_as_twins == 28
