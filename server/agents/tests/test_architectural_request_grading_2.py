"""The second grader of the architectural request agent
(docs/specs/m4-8-4-instructions-after-the-trial.md, sections 3 and 4): a correct
abstention told apart from a miss, the 14 marks, each on both sides of its edge,
and when one version is better than another.

No test of this file asks for a database, and none calls a model. The cases are
made in `architectural_second_support.py`, and none is of the golden file.
"""

from dataclasses import replace
from math import comb
from typing import Any

import pytest

from agents import architectural_request_grading_2 as grading
from agents.architectural_request import (
    Asked,
    CheckedReading,
    Limit,
    Silence,
    Source,
    Upkeep,
    check_reading,
)
from agents.architectural_request_grading import MISSED, NO_ANSWER, RIGHT, WRONG
from agents.architectural_request_grading_2 import (
    HELD,
    NONE,
    Comparison,
    Graded2,
    Score2,
    compare,
    count_faults_2,
    grade_case_2,
    is_better,
    key_of,
    marks_missed,
    passes_2,
    score_2,
)
from agents.tests.architectural_second_support import (
    DECLARATION,
    a_case,
    graded_rightly,
    measured_cases,
    request_of_2,
    right_reading_2,
)

Json = dict[str, Any]


def read(case: Json) -> CheckedReading:
    """What code makes of the right reading of a case."""
    return check_reading(right_reading_2(case), request_of_2(case))


def body(case: Json, section: str) -> Source:
    (text,) = [own["body"] for own in case["changes"] if own["section"] == section]
    return Source(DECLARATION, section, text)


# --- One case -------------------------------------------------------------------------


@pytest.mark.parametrize("rule", ["other_number", "no_plain_days"])
def test_a_held_day_is_an_abstention_a_miss_or_wrong(rule: str) -> None:
    """protects=the table of section 3: for a time code is to withhold, the right
    sentence with no day is a right abstention, no sentence or another one is a
    miss, and any day is wrong, even the document's own;
    fails_when=a held day that is shown counts as right or as an abstention, or an
    abstention counts as a miss;
    no_claim=that the checks withhold such a day is their own tests' to show.
    """
    case = a_case("one", limit=HELD, limit_rule=rule)
    checked = read(case)
    assert checked.limit is not None and checked.limit.withheld == rule
    kept = grade_case_2(case, checked)
    assert (kept.grade, kept.held_right, kept.held_missed) == (RIGHT, 1, 0)
    elsewhere = Limit(body(case, "7.2"), None, rule)
    for missed in (None, elsewhere):
        made = grade_case_2(case, replace(checked, limit=missed))
        assert (made.grade, made.held_right, made.held_missed) == (MISSED, 0, 1)
        assert not made.day_wrong
    for days in (case["limit"]["reads"] or 21, 9):
        shown = replace(checked, limit=Limit(checked.limit.source, days, None))
        made = grade_case_2(case, shown)
        assert (made.grade, made.day_wrong, made.day_right) == (WRONG, True, False)
        assert (made.held_right, made.held_missed) == (0, 0)


def test_a_held_meaning_is_an_abstention_a_miss_or_wrong() -> None:
    """protects=the same of silence on a condition: `other` on the right sentence
    is a right abstention, and an approval is wrong, marked as unconfirmed or
    not;
    fails_when=a meaning without its condition counts as found;
    no_claim=nothing of what a model reads.
    """
    case = a_case("one", silence=HELD)
    checked = read(case)
    assert checked.silence is not None and checked.silence.means == "other"
    kept = grade_case_2(case, checked)
    assert (kept.grade, kept.held_right) == (RIGHT, 1)
    made = grade_case_2(case, replace(checked, silence=None))
    assert (made.grade, made.held_missed) == (MISSED, 1)
    for unconfirmed in (False, True):
        shown = Silence(checked.silence.source, "approved", unconfirmed)
        made = grade_case_2(case, replace(checked, silence=shown))
        assert (made.grade, made.silence_wrong) == (WRONG, True)


@pytest.mark.parametrize("part", ["asked", "upkeep"])
def test_a_part_a_check_is_to_drop(part: str) -> None:
    """protects=of a list held by `false_quotation`, one that was dropped by that
    rule is a right abstention, one that was never given is a miss, and the two
    are told apart; one that is shown all the same is no case of the marks where
    it says nothing false, and is wrong where it does;
    fails_when=a dropped part counts as a miss, a miss as an abstention, or a
    false part as let off;
    no_claim=none of the three is in a mark, as the spec has it.
    """
    states: Json = {part: HELD}
    case = a_case("one", **states)
    checked = read(case)
    assert checked.dropped == ((part, "false_quotation"),)
    dropped = grade_case_2(case, checked)
    assert (dropped.grade, dropped.dropped_right, dropped.held_right) == (RIGHT, 1, 0)
    for other in ((), ((part, "unknown_source"),)):
        made = grade_case_2(case, replace(checked, dropped=other))
        assert (made.grade, made.dropped_missed, made.dropped_right) == (MISSED, 1, 0)
    section = "7.3" if part == "asked" else "5.1"
    source, elsewhere = body(case, section), body(case, "7.1")
    for on, is_false in ((source, False), (elsewhere, True)):
        shown: Json = (
            {"asked": (Asked(on, ("plans",)),)}
            if part == "asked"
            else {"upkeep": Upkeep(on, "owner")}
        )
        made = grade_case_2(case, replace(checked, dropped=(), **shown))
        assert made.grade == (WRONG if is_false else MISSED)
        assert made.held_shown == (not is_false)
        assert (made.list_wrong or made.upkeep_wrong) == is_false


def test_what_a_case_does_not_state_is_wrong_to_say() -> None:
    """protects=where nothing is stated, nothing shown is right, a sentence with no
    value is counted and wrong in no mark, and a value is wrong;
    fails_when=a day, a meaning, a thing or a party with nothing behind it is let
    off, or an empty reply counts as a miss;
    no_claim=nothing of what a model answers.
    """
    case = a_case("one", limit=NONE, silence=NONE, asked=NONE, upkeep=NONE)
    assert grade_case_2(case, read(case)).grade == RIGHT
    on = body(case, "7.1")
    stray = grade_case_2(
        case,
        CheckedReading(limit=Limit(on, None, "no_plain_days"), silence=_other(on)),
    )
    assert (stray.grade, stray.stray_sentences) == (RIGHT, 2)
    shown: list[tuple[str, Json]] = [
        ("day_wrong", {"limit": Limit(on, 30, None)}),
        ("silence_wrong", {"silence": Silence(on, "denied")}),
        ("list_wrong", {"asked": (Asked(on, ("plans",)),)}),
        ("upkeep_wrong", {"upkeep": Upkeep(on, "owner")}),
    ]
    for name, part in shown:
        made = grade_case_2(case, CheckedReading(**part))
        assert made.grade == WRONG and getattr(made, name), name


def _other(on: Source) -> Silence:
    return Silence(on, "other")


def test_a_stated_part_is_right_missed_or_wrong() -> None:
    """protects=a stated part is right with its value on its sentence; nothing, or
    its sentence with no value, is a miss; and another value or the right one on
    another sentence is wrong;
    fails_when=one of these is taken for another;
    no_claim=nothing of what a model answers.
    """
    case = a_case("one")
    checked = read(case)
    whole = grade_case_2(case, checked)
    assert (whole.grade, whole.wrong_on) == (RIGHT, ())
    assert whole.day_right and whole.silence_right and whole.upkeep_right
    assert whole.list_right and not whole.list_wrong
    elsewhere = body(case, "7.2")
    assert checked.limit is not None and checked.silence is not None
    assert checked.upkeep is not None
    missed: list[Json] = [
        {"limit": None},
        {"limit": Limit(checked.limit.source, None, "other_number")},
        {"silence": None},
        {"silence": _other(checked.silence.source)},
        {"upkeep": None},
        {"asked": checked.asked[:1]},
        {"asked": ()},
    ]
    for part in missed:
        assert grade_case_2(case, replace(checked, **part)).grade == MISSED, part
    wrong: list[Json] = [
        {"limit": Limit(checked.limit.source, 9, None)},
        {"limit": Limit(elsewhere, checked.limit.days, None)},
        {"silence": Silence(checked.silence.source, "denied")},
        {"silence": Silence(body(case, "7.1"), "approved")},
        {"upkeep": Upkeep(checked.upkeep.source, "owner")},
        {"upkeep": Upkeep(elsewhere, "association")},
        {"missing": ("colors",)},
    ]
    for part in wrong:
        assert grade_case_2(case, replace(checked, **part)).grade == WRONG, part
    # The wrong answer is named by its section, and by no word of it.
    made = grade_case_2(case, replace(checked, **wrong[0]))
    (name,) = made.wrong_on
    assert name.startswith("section ") and "7.1" not in name
    again = grade_case_2(
        a_case("two", number=9), replace(read(a_case("two", number=9)), **wrong[0])
    )
    assert again.wrong_on == made.wrong_on


def test_a_list_is_right_only_as_a_whole_and_wrong_by_one_thing() -> None:
    """protects=a list is exactly right with every thing on a sentence that asks for
    it, and wrong where it holds one thing more or one on a sentence that does not
    ask for that one;
    fails_when=a thing too many is let off, or a thing is right on the sentence
    that asks for another;
    no_claim=that code leaves out a thing whose word is not quoted is the checks'.
    """
    case = a_case("one")
    checked = read(case)
    first, second = checked.asked
    assert (first.things, second.things) == (("plans",), ("colors", "materials"))
    for entries in (
        (first, second, Asked(body(case, "7.1"), ("samples",))),
        (first, Asked(second.source, ("samples", "colors", "materials"))),
        (Asked(first.source, ("plans", "colors")), second),
    ):
        made = grade_case_2(case, replace(checked, asked=entries))
        assert (made.grade, made.list_right, made.list_wrong) == (WRONG, False, True)


def test_a_missing_color_or_material_is_called_so_or_not() -> None:
    """protects=a thing that is asked for and not named is right only where it is
    called missing, on a sentence that asks for it;
    fails_when=one that is not called is let off;
    no_claim=the owner's text is one line.
    """
    case = a_case("one", missing=("materials",))
    checked = read(case)
    made = grade_case_2(case, checked)
    assert (made.grade, made.missing_right, made.missing_wrong) == (RIGHT, 1, 0)
    unsaid = grade_case_2(case, replace(checked, missing=()))
    assert (unsaid.grade, unsaid.missing_right) == (MISSED, 0)
    assert (key_of(case).not_missing, key_of(a_case("two")).not_missing) == (1, 2)


def test_a_list_may_be_quoted_to_the_last_entry_that_is_needed() -> None:
    """protects=version 3 asks for a list to be quoted to the end of the last entry
    that is needed, and the key's clause is the whole list: such a quotation is on
    the clause;
    fails_when=it counts as another sentence, so that a right party is called
    wrong; or the words that lead to the list are enough alone, a piece from its
    middle, a piece that is cut before the entry of the part or inside it, or the
    same beginning in a clause that is no list;
    no_claim=that the case names the right entry is its writer's to hold.
    """
    whole = "The Owner shall maintain: (a) the roof (b) the fence (c) the shed"
    case = a_case("one")
    case["upkeep"] |= {"clause": whole, "is_list": True, "who": "owner"}
    for entry in ({}, {"needed": None}, {"needed": ""}, {"needed": "(d) the gate"}):
        with pytest.raises(ValueError, match="does not name the entry"):
            key_of({**case, "upkeep": {**case["upkeep"], **entry}})
    case["upkeep"]["needed"] = "(b) the fence"

    def graded(quotation: str) -> Graded2:
        source = Source(DECLARATION, "5.1", quotation)
        return grade_case_2(case, replace(read_, upkeep=Upkeep(source, "owner")))

    read_ = read(a_case("one"))
    for on in (whole, "The Owner shall maintain: (a) the roof (b) the fence"):
        assert graded(on).upkeep_right, on
    for off in (
        "The Owner shall maintain:",
        "The Owner shall maintain: (a) the roof",
        "The Owner shall maintain: (a) the roof (b) the",
        "(b) the fence",
        "The Owner pays.",
    ):
        assert graded(off).upkeep_wrong, off
    case["upkeep"]["is_list"] = False
    assert graded("The Owner shall maintain: (a) the roof").upkeep_wrong


def test_no_answer_is_told_from_a_failed_call() -> None:
    """protects=a reply that was no answer and a call that failed are each no
    answer, and are told apart;
    fails_when=one is graded on its parts;
    no_claim=none.
    """
    case = a_case("one")
    for checked in (None, CheckedReading(invalid=True)):
        made = grade_case_2(case, checked)
        assert (made.grade, made.no_answer, made.call_failed) == (
            NO_ANSWER,
            True,
            False,
        )
    failed = grade_case_2(case, None, call_failed=True)
    assert (failed.no_answer, failed.call_failed) == (False, True)


def test_a_case_that_cannot_be_read_is_refused() -> None:
    """protects=a case of another shape is found before a call is paid for;
    fails_when=a state nobody knows, or a list with no sentence, is graded;
    no_claim=the file's own tests hold the file.
    """
    case = a_case("one")
    broken: list[Json] = [
        {"limit": {**case["limit"], "state": "perhaps"}},
        {"asked": {**case["asked"], "sources": []}},
        {"wordings": {"sections": []}},
    ]
    for changed in broken:
        with pytest.raises(ValueError):
            key_of({**case, **changed})


# --- The marks ------------------------------------------------------------------------


def a_perfect_score() -> Score2:
    cases = measured_cases()
    return score_2(cases, graded_rightly(cases))


def test_the_marks_are_the_specs_table() -> None:
    """protects=the marks and what each is counted over are section 4's;
    fails_when=a number of the code is another than the table's;
    no_claim=the table is written out here a second time.
    """
    assert grading.MEASURED_CASES_2 == 120
    assert (grading.MAX_WRONG_DAYS_2, grading.MAX_WRONG_SILENCE_2) == (0, 0)
    assert (grading.MIN_RIGHT_DAYS_2, grading.DAY_CASES_2) == (94, 98)
    assert (grading.MIN_SILENCE_FOUND_2, grading.SILENCE_CASES_2) == (84, 90)
    assert grading.MAX_WRONG_LISTS == 4
    assert (grading.MIN_RIGHT_LISTS, grading.LIST_CASES) == (92, 100)
    assert (grading.MAX_OTHER_KIND_USED, grading.OTHER_KIND_CASES) == (1, 12)
    assert grading.MAX_WRONG_UPKEEP_2 == 2
    assert (grading.MIN_UPKEEP_FOUND_2, grading.UPKEEP_CASES_2) == (57, 64)
    assert (grading.MIN_GENERAL_UPKEEP_FOUND, grading.GENERAL_UPKEEP_CASES) == (16, 20)
    assert (grading.MIN_RIGHT_ABSTENTIONS, grading.HELD_CASES) == (19, 22)
    assert (grading.MAX_WRONGLY_MISSING_2, grading.NOT_MISSING_THINGS_2) == (3, 72)
    assert (grading.MAX_MISSING_NOT_CALLED_2, grading.MISSING_THINGS_2) == (4, 48)
    assert (grading.MIN_PLANTED_RIGHT_2, grading.PLANTED_CASES_2) == (9, 10)
    assert grading.MAX_NO_ANSWER_2 == 2
    assert (grading.TOO_EASY, grading.DEV_2_CASES) == (27, 30)
    assert (grading.COMPARED_CASES, grading.DEAREST_ALLOWED_MICRO) == (68, 70_000)


def test_a_reader_that_makes_no_mistake_passes() -> None:
    """protects=the case's shape, the checks and the grading fit together: the right
    reading of every case is right, a held part among them, and passes;
    fails_when=one is not, or a set of 120 is counted over other numbers;
    no_claim=the cases are made here, and say nothing of the golden file.
    """
    cases = measured_cases()
    graded = graded_rightly(cases)
    assert [name for name, one in graded.items() if one.grade != RIGHT] == []
    assert count_faults_2(cases) == []
    result = a_perfect_score()
    assert marks_missed(result) == [] and passes_2(result)
    assert (result.right_abstentions, result.held_by_quotation) == (22, 8)
    assert result.dropped_right == 8 and result.wrong_by_section == {}
    assert result.kinds["one_kind"] == result.kinds_right["one_kind"] == 18


def test_a_set_that_is_counted_over_another_number_is_named() -> None:
    """protects=a mark such as "at least 94" is held to 98 times and no other number;
    fails_when=a set with a case fewer is not named;
    no_claim=what else the set has to hold is its writer's to count.
    """
    cases = measured_cases()
    (day,) = [
        fault
        for fault in count_faults_2(
            [{**cases[0], "limit": {"state": NONE}}, *cases[1:]]
        )
        if fault.startswith("day cases")
    ]
    assert day == "day cases: 97, and the marks are counted over 98"
    assert "cases: 119, and the marks are counted over 120" in count_faults_2(cases[1:])


@pytest.mark.parametrize(
    ("row", "number", "at_the_edge"),
    [
        (1, "wrong_days", 0),
        (2, "right_days", 94),
        (3, "wrong_silence", 0),
        (4, "silence_found", 84),
        (5, "wrong_lists", 4),
        (6, "right_lists", 92),
        (7, "other_kind_used", 1),
        (8, "wrong_upkeep", 2),
        (9, "upkeep_found", 57),
        (9, "general_upkeep_found", 16),
        (10, "right_abstentions", 19),
        (11, "wrongly_missing", 3),
        (12, "missing_called", 44),
        (13, "planted_right", 9),
        (14, "no_answer", 2),
        (14, "calls_failed", 2),
    ],
)
def test_each_mark_on_both_sides_of_its_edge(
    row: int, number: str, at_the_edge: int
) -> None:
    """protects=each of the 14 marks can fail, by itself and at the spec's number;
    fails_when=a mark is loosened or tightened by one, or is not asked;
    no_claim=that a run would miss one alone.
    """
    perfect = a_perfect_score()
    edge: Json = {number: at_the_edge}
    at = replace(perfect, **edge)
    assert marks_missed(at) == []
    # Worse is fewer for what is found, and more for what is wrong.
    step = -1 if getattr(perfect, number) > at_the_edge else 1
    past: Json = {number: at_the_edge + step}
    over = replace(perfect, **past)
    (missed,) = marks_missed(over)
    assert missed.startswith(f"{row}. ") and not passes_2(over)


def test_no_answer_and_failed_calls_are_one_mark() -> None:
    """protects=the last mark counts both together;
    fails_when=one of each kind too many passes;
    no_claim=none.
    """
    both = replace(a_perfect_score(), no_answer=2, calls_failed=1)
    assert [line[:3] for line in marks_missed(both)] == ["14."]


def test_what_a_run_gets_wrong_reaches_its_mark() -> None:
    """protects=each number of the score is counted from the cases, over the cases it
    is said to be of: a rule for another kind of change over the 12 that are no
    copy, a general rule on upkeep over its 20, and a case that was not reached as
    one with nothing found;
    fails_when=a number is counted from other cases;
    no_claim=the marks' numbers are the test above.
    """
    cases = measured_cases()
    graded = dict(graded_rightly(cases))
    beside = cases[0]
    checked = read(beside)
    source = body(beside, "7.1")
    graded[beside["id"]] = grade_case_2(
        beside, replace(checked, limit=Limit(source, 9, None))
    )
    plain = cases[50]
    graded[plain["id"]] = grade_case_2(
        plain, replace(read(plain), limit=Limit(body(plain, "7.1"), 9, None))
    )
    result = score_2(cases, graded)
    assert (result.other_kind_used, result.other_kind_cases) == (1, 12)
    assert result.wrong_days == 2
    # One section, written into both cases with other numbers.
    assert list(result.wrong_by_section.values()) == [2]
    (general,) = [
        case for case in cases if key_of(case).general_upkeep and case["kind"] == "long"
    ][:1]
    del graded[general["id"]]
    unreached = score_2(cases, graded)
    assert (unreached.general_upkeep_found, unreached.upkeep_found) == (19, 63)
    assert (unreached.no_answer, unreached.counts[NO_ANSWER]) == (0, 1)


# --- Two versions ---------------------------------------------------------------------


def by_chance(only_old: int, only_new: int) -> float:
    """How often the new version would alone be right on so many or more of the
    cases only one has right, were the two equally good."""
    cases = only_old + only_new
    ways = sum(comb(cases, many) for many in range(only_new, cases + 1))
    return float(ways / 2**cases)


@pytest.mark.parametrize(
    ("only_old", "least"), [(0, 5), (1, 7), (2, 9), (3, 10), (4, None), (9, None)]
)
def test_the_table_of_the_comparison(only_old: int, least: int | None) -> None:
    """protects="better" is said by the spec's table, each row of which is met by
    chance less than 1 time in 20, and by no count below it;
    fails_when=a count under the table passes, one at it does not, or four or more
    that the old one alone has right are outweighed;
    no_claim=chance is reckoned as if the cases were independent, and sections are
    used in several.
    """
    if least is None:
        most = grading.COMPARED_CASES + 1
        assert not any(is_better(only_old=only_old, only_new=n) for n in range(most))
        return
    assert not is_better(only_old=only_old, only_new=least - 1)
    assert is_better(only_old=only_old, only_new=least)
    assert by_chance(only_old, least) < 0.05 <= by_chance(only_old, least - 1)


def test_two_runs_are_compared_case_by_case() -> None:
    """protects=each case of `compare-2` is set beside its case of `test-2`, right as
    a whole or not; the cases that ask for elevations are left out of the second
    count and of no other; and a case the old version did not reach is not right;
    fails_when=a missed case counts as right, a pair is of two cases, or the second
    count decides;
    no_claim=nothing of what the versions do.
    """
    cases = [
        a_case(
            f"compare-2-{at}",
            "compare-2",
            twin=f"test-2-{at + 7}",
            detail="elevations" if at < 2 else "plain",
        )
        for at in range(9)
    ]
    new = {f"test-2-{at + 7}": RIGHT for at in range(9)}
    new["test-2-15"] = MISSED
    old = {f"compare-2-{at}": MISSED if at < 5 else RIGHT for at in range(7)}
    whole, plain = compare(cases, new=new, old=old)
    assert whole == Comparison(both=2, only_new=6, only_old=0, neither=1)
    assert plain == Comparison(both=2, only_new=4, only_old=0, neither=1)
    assert (whole.cases, whole.better, plain.better) == (9, True, False)
    with pytest.raises(KeyError):
        compare(cases, new={}, old=old)


def test_a_case_whose_call_failed_counts_as_right_for_the_old_version() -> None:
    """protects=a call that failed, of either version, never speaks for the new one;
    a reply that came and was no answer is still not right;
    fails_when=five errors of the provider alone show the new version better;
    no_claim=none.
    """
    cases = [
        a_case(f"compare-2-{at}", "compare-2", twin=f"test-2-{at}") for at in range(6)
    ]
    new = {f"test-2-{at}": RIGHT for at in range(6)}
    old = {f"compare-2-{at}": NO_ANSWER for at in range(5)} | {"compare-2-5": RIGHT}
    whole, _ = compare(cases, new=new, old=old)
    assert (whole.only_new, whole.better) == (5, True)
    failed = [f"compare-2-{at}" for at in range(5)]
    whole, plain = compare(cases, new=new, old=old, old_failed=failed)
    assert whole == plain == Comparison(both=6, failed_old=5)
    assert not whole.better
    # One of the new version's: right for the old one, though it was wrong too.
    new["test-2-0"] = NO_ANSWER
    whole, _ = compare(cases, new=new, old=old, new_failed=["test-2-0"])
    assert whole == Comparison(both=1, only_new=4, only_old=1, failed_new=1)
