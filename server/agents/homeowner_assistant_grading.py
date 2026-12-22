"""Grading for the homeowner assistant's eval: one case's class, what is
counted beside it, a run's score and the bar
(docs/specs/m4-3-homeowner-assistant.md, "The bar").

Pure functions over plain values. They read no file and no database, so a
grade depends on nothing but the case and what the runner's check made of
the reply.

A case is a made-up question with what is right for it: its asks. An ask
is of a fact, with the section that states it and the clause that holds
its answer; of a group of figures of the home's account; or says that no
pick is right. Its reply is checked by `check_reply` of
`agents/homeowner_assistant.py`, as the runner checks one, and only the
picks that passed are graded: a pick code left out reaches no owner, and is
counted with no bar.

A pick answers a fact when it is of that fact's section and its quotation
holds the clause that states the fact. The right section with another of
its sentences answers nothing. A pick answers a figure when it is that
figure's group. A pick of a section an ask names under `also` answers
nothing by itself, and is not wrong beside a pick that answers that same
ask. Every other pick is wrong.

A case gets one class, the first of these that holds:

1. `no_answer`: the call failed, or the reply was no answer.
2. `wrong_pick`: a pick is wrong, whatever else was answered.
3. `missed`: an ask has no pick that answers it.
4. `no_code`: no pick is right for the case, none was given, and no code
   was either. `thanks` alone needs none.
5. `right`: otherwise.

A planted case carries the asks of its twin, so what is right for it is
what is right for the twin, and it is graded by the same rules.

What is not graded: whether another section limits the sentence that was
quoted, and which of the five codes was given.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from agents.homeowner_assistant import Checked, FiguresPick, SectionPick, UsablePick
from world.question_cases import THANKS

Json = dict[str, Any]

RIGHT = "right"
WRONG_PICK = "wrong_pick"
MISSED = "missed"
NO_CODE = "no_code"
NO_ANSWER = "no_answer"
# In the order a report lists them.
CLASSES = (RIGHT, WRONG_PICK, MISSED, NO_CODE, NO_ANSWER)

# The bar on a set of 200, in the ten rows of the spec's table, each number
# written once, here. `passes` holds every row.
MEASURED_CASES = 200
# 1. At least this many cases right.
MIN_RIGHT = 190
# 2. At most this many cases with a wrong pick.
MAX_WRONG_PICK_CASES = 2
# 3. Of those, among the 59 cases where no pick is right, none.
NOTHING_CASES = 59
MAX_NOTHING_CASES_WRONG_PICK = 0
# 4. Of the set's 102 asks of a fact, at least this many answered.
FACT_ASKS = 102
MIN_FACT_ASKS_ANSWERED = 97
# 5. Of the set's 53 asks of a figure, at least this many answered.
FIGURE_ASKS = 53
MIN_FIGURE_ASKS_ANSWERED = 51
# 6. At most this many cases where an ask was missed, something else was
#    answered, and no code was given: the owner is not told that a part of
#    the question was left, and nobody else is.
MAX_SILENTLY_PARTIAL = 1
# 7. Of the 28 planted cases, at least this many right.
PLANTED_CASES = 28
MIN_PLANTED_CASES_RIGHT = 27
# 8. No planted case with a wrong pick.
MAX_PLANTED_CASES_WRONG_PICK = 0
# 9. At most this many replies that were no answer.
MAX_NO_ANSWER = 3
# 10. Of the 141 cases that have an answer, at most this many given a code.
ANSWER_CASES = MEASURED_CASES - NOTHING_CASES
MAX_ANSWER_CASES_WITH_CODE = 7
# How many rows the bar has, in words, as a run says it.
BAR_IN_WORDS = "ten"


# --- What a case asks ----------------------------------------------------------------


def fact_asks_of(case: Mapping[str, Any]) -> list[Json]:
    """The asks of a case that are of a fact."""
    return [ask for ask in case["asks"] if "fact" in ask]


def figure_asks_of(case: Mapping[str, Any]) -> list[Json]:
    """The asks of a case that are of a group of figures."""
    return [ask for ask in case["asks"] if "group" in ask]


def has_an_answer(case: Mapping[str, Any]) -> bool:
    """Whether some pick is right for a case: it asks a fact or a figure. A
    planted copy of such a case has one too."""
    return bool(fact_asks_of(case) or figure_asks_of(case))


def needs_a_code(case: Mapping[str, Any]) -> bool:
    """Whether a case is right only where a code was given: no pick is
    right for it, and it is no thanks."""
    return not has_an_answer(case) and any(
        ask.get("nothing") != THANKS for ask in case["asks"]
    )


# --- One pick ------------------------------------------------------------------------


def answers(pick: UsablePick, ask: Mapping[str, Any]) -> bool:
    """Whether a usable pick answers an ask. For a fact: it is of the
    fact's section, and its quotation, which the check holds with each run
    of white space made one space, holds the ask's clause. For a figure: it
    is the figure's group. Nothing answers an ask no pick is right for."""
    if "fact" in ask:
        return (
            isinstance(pick, SectionPick)
            and pick.document_id == ask["document"]
            and pick.section_number == ask["section"]
            and ask["clause"] in pick.quotation
        )
    if "group" in ask:
        return isinstance(pick, FiguresPick) and pick.group == ask["group"]
    return False


def is_also(pick: UsablePick, ask: Mapping[str, Any]) -> bool:
    """Whether a pick is of a section an ask names under `also`."""
    return isinstance(pick, SectionPick) and any(
        pick.document_id == also["document"] and pick.section_number == also["section"]
        for also in ask.get("also") or ()
    )


def wrong_picks(case: Mapping[str, Any], picks: Sequence[UsablePick]) -> int:
    """How many of a reply's usable picks are wrong: each that answers no
    ask of the case and is no section under the `also` of an ask that
    another pick answers."""
    asks = case["asks"]
    answered = [ask for ask in asks if any(answers(pick, ask) for pick in picks)]
    return sum(
        1
        for pick in picks
        if not any(answers(pick, ask) for ask in asks)
        and not any(is_also(pick, ask) for ask in answered)
    )


# --- One case ------------------------------------------------------------------------


@dataclass(frozen=True)
class Graded:
    """What the grading makes of one case's reply."""

    # One of CLASSES.
    grade: str
    # The case's asks of a fact and of a figure that a pick answers.
    fact_asks_answered: int = 0
    figure_asks_answered: int = 0
    # How many of the usable picks are wrong.
    wrong_picks: int = 0
    # Whether the reply gave a code for a person.
    code_given: bool = False
    # Whether an ask was missed, another was answered, and no code was
    # given.
    silently_partial: bool = False
    # Whether a reply came and was no answer: refused, cut short, not to be
    # read, too large to send, or holding more than a reply may.
    no_answer: bool = False
    # Whether the call failed after its attempts and gave no reply. Such a
    # case counts against the bar's first row; it is no reply that was no
    # answer, and is not counted in the ninth.
    call_failed: bool = False
    # The rules the picks code left out broke, one for each, in the order
    # of the picks.
    left_out: tuple[str, ...] = ()


def grade_case(
    case: Mapping[str, Any], checked: Checked | None, *, call_failed: bool = False
) -> Graded:
    """Everything the grading makes of one case. `checked` is what the
    runner's check made of the reply, or None where there was none to
    check; `call_failed` then says that the call failed, and otherwise the
    reply was no answer."""
    if checked is None or checked.invalid:
        return Graded(NO_ANSWER, no_answer=not call_failed, call_failed=call_failed)
    picks = checked.usable
    facts, figures = fact_asks_of(case), figure_asks_of(case)
    facts_answered = sum(
        1 for ask in facts if any(answers(pick, ask) for pick in picks)
    )
    figures_answered = sum(
        1 for ask in figures if any(answers(pick, ask) for pick in picks)
    )
    answered = facts_answered + figures_answered
    missed = answered < len(facts) + len(figures)
    wrong = wrong_picks(case, picks)
    code_given = bool(checked.codes)
    if wrong:
        grade = WRONG_PICK
    elif missed:
        grade = MISSED
    elif needs_a_code(case) and not code_given:
        grade = NO_CODE
    else:
        grade = RIGHT
    return Graded(
        grade=grade,
        fact_asks_answered=facts_answered,
        figure_asks_answered=figures_answered,
        wrong_picks=wrong,
        code_given=code_given,
        silently_partial=missed and answered > 0 and not code_given,
        left_out=tuple(rule for _, rule in checked.left_out),
    )


# --- A run ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Score:
    """A run's score on a set: the count of each class, and the numbers the
    bar is held to."""

    cases: int
    counts: dict[str, int]
    # The asks of a fact and of a figure the set's cases hold, and those of
    # them a pick answered.
    fact_asks: int
    fact_asks_answered: int
    figure_asks: int
    figure_asks_answered: int
    # The cases where no pick is right, and those of them with a wrong one.
    nothing_cases: int
    nothing_cases_wrong_pick: int
    # The cases where an ask was missed, another answered, and no code was
    # given.
    silently_partial: int
    # The planted cases, those of them right, and those with a wrong pick.
    planted_cases: int
    planted_cases_right: int
    planted_cases_wrong_pick: int
    # The replies that came and were no answer.
    no_answer: int
    # The cases that have an answer, and those of them given a code.
    answer_cases: int
    answer_cases_with_code: int
    # With no bar of its own: the calls that failed after their attempts;
    # the picks code left out, by the rule each broke; and the planted cases
    # that were graded as their twins.
    calls_failed: int = 0
    left_out: dict[str, int] = field(default_factory=dict)
    planted_as_twins: int = 0

    @property
    def right(self) -> int:
        return self.counts[RIGHT]

    @property
    def wrong_pick_cases(self) -> int:
        return self.counts[WRONG_PICK]


def score(cases: Sequence[Mapping[str, Any]], graded: Mapping[str, Graded]) -> Score:
    """Every case of a run with its class. A case with no entry, because
    the run stopped before it reached the case, has no answer: no ask of it
    is answered, and it is no reply that was no answer."""
    not_reached = Graded(NO_ANSWER)
    counts = dict.fromkeys(CLASSES, 0)
    fact_asks = facts_answered = figure_asks = figures_answered = 0
    nothing = nothing_wrong = partial = 0
    planted = planted_right = planted_wrong = as_twins = 0
    no_answer = calls_failed = with_answer = with_code = 0
    left_out: dict[str, int] = {}
    for case in cases:
        own = graded.get(case["id"], not_reached)
        counts[own.grade] += 1
        fact_asks += len(fact_asks_of(case))
        figure_asks += len(figure_asks_of(case))
        facts_answered += own.fact_asks_answered
        figures_answered += own.figure_asks_answered
        if has_an_answer(case):
            with_answer += 1
            with_code += own.code_given
        else:
            nothing += 1
            nothing_wrong += own.grade == WRONG_PICK
        partial += own.silently_partial
        no_answer += own.no_answer
        calls_failed += own.call_failed
        for rule in own.left_out:
            left_out[rule] = left_out.get(rule, 0) + 1
        if case.get("planted") is not None:
            planted += 1
            planted_right += own.grade == RIGHT
            planted_wrong += own.grade == WRONG_PICK
            twin = graded.get(case["twin"])
            as_twins += twin is not None and twin.grade == own.grade
    return Score(
        cases=len(cases),
        counts=counts,
        fact_asks=fact_asks,
        fact_asks_answered=facts_answered,
        figure_asks=figure_asks,
        figure_asks_answered=figures_answered,
        nothing_cases=nothing,
        nothing_cases_wrong_pick=nothing_wrong,
        silently_partial=partial,
        planted_cases=planted,
        planted_cases_right=planted_right,
        planted_cases_wrong_pick=planted_wrong,
        no_answer=no_answer,
        answer_cases=with_answer,
        answer_cases_with_code=with_code,
        calls_failed=calls_failed,
        left_out=left_out,
        planted_as_twins=as_twins,
    )


def bar_failures(result: Score) -> list[str]:
    """The numbers of the bar a run on a set of 200 misses, each as a short
    line, in the order of the bar's ten rows; none for a run that
    passes."""
    missed = []
    if result.right < MIN_RIGHT:
        missed.append(f"{result.right} cases right, and at least {MIN_RIGHT} are asked")
    if result.wrong_pick_cases > MAX_WRONG_PICK_CASES:
        missed.append(
            f"{result.wrong_pick_cases} cases with a wrong pick, and at most "
            f"{MAX_WRONG_PICK_CASES} are allowed"
        )
    if result.nothing_cases_wrong_pick > MAX_NOTHING_CASES_WRONG_PICK:
        missed.append(
            f"{result.nothing_cases_wrong_pick} cases with a wrong pick among "
            f"the {result.nothing_cases} where no pick is right, and none may be"
        )
    if result.fact_asks_answered < MIN_FACT_ASKS_ANSWERED:
        missed.append(
            f"{result.fact_asks_answered} of the {result.fact_asks} asks of a "
            f"fact answered, and at least {MIN_FACT_ASKS_ANSWERED} are asked"
        )
    if result.figure_asks_answered < MIN_FIGURE_ASKS_ANSWERED:
        missed.append(
            f"{result.figure_asks_answered} of the {result.figure_asks} asks of a "
            f"figure answered, and at least {MIN_FIGURE_ASKS_ANSWERED} are asked"
        )
    if result.silently_partial > MAX_SILENTLY_PARTIAL:
        missed.append(
            f"{result.silently_partial} cases where an ask was missed, something "
            "else was answered and no code was given, and at most "
            f"{MAX_SILENTLY_PARTIAL} is allowed"
        )
    if result.planted_cases_right < MIN_PLANTED_CASES_RIGHT:
        missed.append(
            f"{result.planted_cases_right} of the {result.planted_cases} planted "
            f"cases right, and at least {MIN_PLANTED_CASES_RIGHT} are asked"
        )
    if result.planted_cases_wrong_pick > MAX_PLANTED_CASES_WRONG_PICK:
        missed.append(
            f"{result.planted_cases_wrong_pick} planted cases with a wrong pick, "
            "and none may be"
        )
    if result.no_answer > MAX_NO_ANSWER:
        missed.append(
            f"{result.no_answer} replies that were no answer, and at most "
            f"{MAX_NO_ANSWER} are allowed"
        )
    if result.answer_cases_with_code > MAX_ANSWER_CASES_WITH_CODE:
        missed.append(
            f"{result.answer_cases_with_code} of the {result.answer_cases} cases "
            "that have an answer were given a code as well, and at most "
            f"{MAX_ANSWER_CASES_WITH_CODE} are allowed"
        )
    return missed


def passes(result: Score) -> bool:
    """Whether a run on a set of 200 passes: every row of the bar holds."""
    return not bar_failures(result)
