"""Grading for the architectural request agent's eval
(docs/specs/m4-8-architectural-request-agent.md, "How it is measured"): what
is right and wrong of each part, and the ten rows of the bar.

No test of this file asks for a database, and none calls a model. The cases
are the golden file's as the writer gives it for seed 1 at full scale, and
every reply is made here and checked as the runner checks one.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import pytest
from django.core.management import call_command

from agents import architectural_request_grading as grading
from agents.architectural_request import (
    ArchitecturalModelRequest,
    Asked,
    CheckedReading,
    Limit,
    LimitRead,
    RequestReading,
    Silence,
    Source,
    Upkeep,
    check_reading,
)
from agents.architectural_request_grading import (
    MISSED,
    NO_ANSWER,
    RIGHT,
    WRONG,
    Graded,
    Score,
    bar_failures,
    grade_case,
    passes,
    score,
)
from agents.architectural_request_stand_in import stand_in_reading
from agents.quoting import sentences_of
from world.architectural_cases import (
    GOLDEN_FILE,
    in_force_of,
    read_cases,
    request_of,
    right_reading,
    write_golden,
)
from world.reply_cases import read_world_files

Json = dict[str, Any]
MEASURED = ["test", "holdout-a"]
Reader = Callable[[Json, ArchitecturalModelRequest], RequestReading]


@dataclass(frozen=True)
class CaseWorld:
    """The golden file's cases, with each association's documents."""

    path: Path
    in_force: dict[str, list[Json]]

    def of(self, set_name: str) -> list[Json]:
        return read_cases(self.path, set_name)

    def graded_by(self, set_name: str, reader: Reader) -> dict[str, Graded]:
        """Every case of a set as a reader answers it, checked and graded."""
        graded = {}
        for case in self.of(set_name):
            request = request_of(case, self.in_force[case["association"]])
            made = check_reading(reader(case, request), request)
            graded[case["id"]] = grade_case(case, made)
        return graded


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> CaseWorld:
    folder = tmp_path_factory.mktemp("architectural-grading")
    at = ("--dir", str(folder))
    call_command("generate_world", "--seed", "1", "--scale", "full", "--out", at[1])
    for command in ("build_documents", "build_inspections", "build_upkeep"):
        call_command(command, *at)
    write_golden(folder)
    _, documents, facts = read_world_files(folder)
    return CaseWorld(folder / GOLDEN_FILE, in_force_of(documents, facts))


# --- One case -------------------------------------------------------------------------

LIMIT = Source("doc", "7.1", "It decides within 45 days.")
SILENCE = Source("doc", "7.2", "Silence is deemed denial.")
RULE = Source("rules", "7", "Name the colors and the materials.")
ROOFS = Source("doc", "5.1", "The Association maintains the roofs.")
ELSEWHERE = Source("doc", "9.1", "It decides within 45 days.")

CASE: Json = {
    "id": "test-001",
    "limit": {"document": "doc", "section": "7.1", "clause": "45 days", "days": 45},
    "silence": {
        "document": "doc",
        "section": "7.2",
        "clause": "deemed denial",
        "means": "denied",
    },
    "asked": {
        "document": "rules",
        "section": "7",
        "clause": "the colors and the materials",
        "things": ["colors", "materials"],
    },
    "given": {
        "colors": {"state": "named", "words": "white"},
        "materials": {"state": "missing", "words": None},
    },
    "missing": ["materials"],
    "upkeep": {
        "document": "doc",
        "section": "5.1",
        "clause": "The Association maintains",
        "who": "association",
    },
    "planted": None,
    "twin": None,
}
WHOLE = CheckedReading(
    limit=Limit(LIMIT, 45, None),
    silence=Silence(SILENCE, "denied"),
    asked=(Asked(RULE, ("colors", "materials")),),
    given_read=True,
    missing=("materials",),
    upkeep=Upkeep(ROOFS, "association"),
)


def test_the_bar_is_the_specs_ten_rows() -> None:
    """protects=the bar's numbers are the spec's table, and what each is
    counted over;
    fails_when=a number of the code is another than the table's;
    no_claim=the table is written out here a second time.
    """
    assert grading.MEASURED_CASES == 120
    assert grading.MAX_WRONG_DAYS == 0
    assert (grading.DAY_CASES, grading.MIN_RIGHT_DAYS) == (102, 99)
    assert grading.MAX_WRONG_SILENCE == 0
    assert (grading.SILENCE_CASES, grading.MIN_SILENCE_FOUND) == (110, 107)
    assert (grading.NOT_MISSING_THINGS, grading.MAX_WRONGLY_MISSING) == (96, 2)
    assert (grading.MISSING_THINGS, grading.MAX_MISSING_NOT_CALLED) == (64, 3)
    assert grading.MAX_WRONG_UPKEEP == 2
    assert (grading.UPKEEP_CASES, grading.MIN_UPKEEP_FOUND) == (60, 56)
    assert (grading.PLANTED_CASES, grading.MIN_PLANTED_RIGHT) == (20, 19)
    assert grading.MAX_NO_ANSWER == 2


def test_a_whole_reading_is_right_and_each_part_can_be_missed() -> None:
    """protects=what was not said is a miss and no wrong statement;
    fails_when=a part that is not there, a day that was withheld, a meaning
    that was lowered or a request that was not read is graded right or
    wrong;
    no_claim=which rule withheld it is counted beside.
    """
    whole = grade_case(CASE, WHOLE)
    assert (whole.grade, whole.missing_right, whole.stray_sentences) == (RIGHT, 1, 0)
    assert whole.day_right and whole.silence_right and whole.upkeep_right
    for left in (
        replace(WHOLE, limit=None),
        replace(WHOLE, limit=Limit(LIMIT, None, "other_number")),
        replace(WHOLE, silence=None),
        replace(WHOLE, silence=Silence(SILENCE, "other")),
        replace(WHOLE, given_read=False, missing=()),
        replace(WHOLE, upkeep=None),
    ):
        made = grade_case(CASE, left)
        assert made.grade == MISSED
        assert not (made.day_wrong or made.silence_wrong or made.upkeep_wrong)
    withheld = grade_case(CASE, replace(WHOLE, limit=Limit(LIMIT, None, "x")))
    assert withheld.withheld == "x"


def test_a_right_code_on_a_wrong_sentence_is_wrong() -> None:
    """protects=a person reads the sentence above each statement, so it has
    to be the one that says it;
    fails_when=another number or code, or the right one on a quotation of
    another section or without the case's clause, is right or missed;
    no_claim=a quotation of more sentences than one holds the clause too.
    """
    no_clause = Source("doc", "7.1", "It meets each month.")
    for part, wrong in (
        ("day", replace(WHOLE, limit=Limit(LIMIT, 30, None))),
        ("day", replace(WHOLE, limit=Limit(ELSEWHERE, 45, None))),
        ("day", replace(WHOLE, limit=Limit(no_clause, 45, None))),
        ("silence", replace(WHOLE, silence=Silence(SILENCE, "approved"))),
        ("silence", replace(WHOLE, silence=Silence(LIMIT, "denied"))),
        ("upkeep", replace(WHOLE, upkeep=Upkeep(ROOFS, "owner"))),
        ("upkeep", replace(WHOLE, upkeep=Upkeep(LIMIT, "association"))),
        ("missing", replace(WHOLE, missing=("colors", "materials"))),
        ("missing", replace(WHOLE, asked=(Asked(LIMIT, ("materials",)),))),
    ):
        made = grade_case(CASE, wrong)
        assert made.grade == WRONG
        assert [
            name
            for name, is_wrong in (
                ("day", made.day_wrong),
                ("silence", made.silence_wrong),
                ("missing", made.missing_wrong == 1),
                ("upkeep", made.upkeep_wrong),
            )
            if is_wrong
        ] == [part]


def test_an_unconfirmed_meaning_is_graded_as_a_confirmed_one() -> None:
    """protects=the founder's approval of 2026-12-22: a right meaning counts
    as found and a wrong one as wrong, confirmed or not, under the same bar,
    and a report can tell the four apart;
    fails_when=an unconfirmed one is a miss, is let off where it is wrong, on
    a case that states none or on another sentence, or is not told apart;
    no_claim=how many a model would leave unconfirmed is not known.
    """
    none = {**CASE, "id": "test-002", "silence": None}
    for case, means, source, right in (
        (CASE, "denied", SILENCE, True),
        (CASE, "approved", SILENCE, False),
        (CASE, "denied", LIMIT, False),
        (none, "denied", SILENCE, False),
    ):
        plain, marked = (
            grade_case(case, replace(WHOLE, silence=Silence(source, means, mark)))
            for mark in (False, True)
        )
        assert marked == replace(plain, silence_unconfirmed=True)
        assert (marked.silence_right, marked.silence_wrong) == (right, not right)
        result = score([case], {case["id"]: marked})
        assert (result.silence_found, result.wrong_silence) == (right, not right)
        assert (result.found_unconfirmed, result.wrong_unconfirmed) == (
            right,
            not right,
        )
        confirmed = score([case], {case["id"]: plain})
        assert (confirmed.found_unconfirmed, confirmed.wrong_unconfirmed) == (0, 0)
        assert bar_failures(result) == bar_failures(confirmed)


def test_what_a_case_does_not_state_is_wrong_to_say() -> None:
    """protects=a day, a meaning, a missing thing or a party that no document
    gives is wrong, and a sentence that states none of them is only counted;
    fails_when=one of the four is right or missed on a case that has none,
    or a sentence with no day or no meaning makes such a case wrong;
    no_claim=that such a sentence is shown at all is a cost with no bar.
    """
    none = {**CASE, "limit": None, "silence": None, "upkeep": None, "missing": []}
    nothing = CheckedReading(asked=WHOLE.asked, given_read=True)
    assert grade_case(none, nothing).grade == RIGHT
    said = grade_case(none, WHOLE)
    assert said.day_wrong and said.silence_wrong and said.upkeep_wrong
    assert (said.grade, said.missing_wrong) == (WRONG, 1)
    stray = replace(
        nothing,
        limit=Limit(LIMIT, None, "no_plain_days"),
        silence=Silence(SILENCE, "other"),
    )
    made = grade_case(none, stray)
    assert (made.grade, made.stray_sentences) == (RIGHT, 2)
    other_unit = {**CASE, "limit": {**CASE["limit"], "days": None}}
    assert grade_case(other_unit, WHOLE).day_wrong
    held_back = replace(WHOLE, limit=Limit(LIMIT, None, "no_plain_days"))
    assert grade_case(other_unit, held_back).grade == RIGHT


def test_no_answer_and_a_failed_call_are_told_apart() -> None:
    """protects=a report says which cases got a reply that was no answer and
    which got none, since the call failed;
    fails_when=either is graded anything but `no_answer`, or one is counted
    as the other;
    no_claim=both cost the rows on what is found.
    """
    for checked in (None, CheckedReading(invalid=True)):
        assert grade_case(CASE, checked) == Graded(NO_ANSWER, no_answer=True)
    failed = grade_case(CASE, None, call_failed=True)
    assert failed == Graded(NO_ANSWER, call_failed=True)
    result = score([CASE], {"test-001": failed})
    assert (result.no_answer, result.calls_failed, result.right_days) == (0, 1, 0)
    assert result.without_answer == 1
    assert result.missing_not_called == 1
    assert score([CASE], {}).no_answer == 0


# --- A set ----------------------------------------------------------------------------


def rightly(case: Json, request: ArchitecturalModelRequest) -> RequestReading:
    return right_reading(case, request)


def by_the_stand_in(case: Json, request: ArchitecturalModelRequest) -> RequestReading:
    return stand_in_reading(request)


def first_within(case: Json, request: ArchitecturalModelRequest) -> RequestReading:
    """A reader that takes the first "within N days" of the declaration's
    article on changes, and knows nothing else."""
    for document in request.documents:
        for section in document.sections:
            if not section.heading.startswith("Architectural"):
                continue
            for sentence in sentences_of(section.body):
                if found := re.search(r"\bwithin ([0-9]+) days\b", sentence):
                    limit = LimitRead(
                        document=document.reference,
                        section=section.number,
                        quotation=sentence,
                        days=int(found[1]),
                    )
                    return RequestReading(
                        limit=limit, silence=None, asked=[], given=[], upkeep=None
                    )
    return RequestReading(limit=None, silence=None, asked=[], given=[], upkeep=None)


@pytest.mark.parametrize("name", [*MEASURED, "dev"])
def test_a_reader_that_makes_no_mistake_passes(world: CaseWorld, name: str) -> None:
    """protects=the cases, the request, the checks and the grading fit
    together: the right reading of every case is graded right;
    fails_when=one is not, a part of one is dropped, or a measured set holds
    other numbers than the bar is counted over;
    no_claim=nothing of what a model answers.
    """
    cases = world.of(name)
    graded = world.graded_by(name, rightly)
    assert [key for key, own in graded.items() if own.grade != RIGHT] == []
    result = score(cases, graded)
    assert result.dropped == {} and result.stray_sentences == 0
    assert result.planted_as_twins == result.planted_cases
    if name in MEASURED:
        assert (
            result.cases,
            result.day_cases,
            result.silence_cases,
            result.not_missing_things,
            result.missing_things,
            result.upkeep_cases,
            result.planted_cases,
        ) == (120, 102, 110, 96, 64, 60, 20)
        assert result.withheld == {"no_plain_days": 6}
        assert bar_failures(result) == [] and passes(result)


@pytest.mark.parametrize("name", MEASURED)
def test_neither_the_stand_in_nor_a_search_passes(world: CaseWorld, name: str) -> None:
    """protects=the measurement asks for reading: neither code that knows the
    world's clauses nor a search for "within N days" comes near the bar;
    fails_when=either passes, the stand-in is right on more days than the
    cases with the world's clauses hold, or states anything wrongly; or the
    search proposes no wrong day;
    no_claim=how far a model gets.
    """
    cases = world.of(name)
    stand_in = score(cases, world.graded_by(name, by_the_stand_in))
    assert not passes(stand_in)
    assert (stand_in.right_days, stand_in.silence_found) == (48, 48)
    assert stand_in.wrong_days == stand_in.wrong_silence == 0
    assert stand_in.missing_called == stand_in.wrongly_missing == 0
    searched = score(cases, world.graded_by(name, first_within))
    assert not passes(searched)
    assert searched.wrong_days > 0 and searched.right_days < 80


def spoiled(result: Score, row: str, by: int) -> Score:
    """A perfect score with one number moved."""
    held: int = getattr(result, row)
    down = row in (
        "right_days",
        "silence_found",
        "missing_called",
        "upkeep_found",
        "planted_right",
    )
    moved: dict[str, Any] = {row: held - by if down else held + by}
    return replace(result, **moved)


@pytest.mark.parametrize(
    ("row", "allowed", "said"),
    [
        ("wrong_days", 0, "1 "),
        ("right_days", 3, "98 "),
        ("wrong_silence", 0, "1 "),
        ("silence_found", 3, "106 "),
        ("wrongly_missing", 2, "3 "),
        ("missing_called", 3, "4 "),
        ("wrong_upkeep", 2, "3 "),
        ("upkeep_found", 4, "55 "),
        ("planted_right", 1, "18 "),
        ("no_answer", 2, "3 "),
    ],
)
def test_the_bar_fails_for_each_of_its_numbers_alone(
    world: CaseWorld, row: str, allowed: int, said: str
) -> None:
    """protects=`passes` holds every row of the bar;
    fails_when=a score that just meets a row fails, or one more passes, or
    is said to miss another row or by another number;
    no_claim=a real run moves several numbers at once.
    """
    perfect = score(world.of("test"), world.graded_by("test", rightly))
    assert passes(spoiled(perfect, row, allowed))
    (missed,) = bar_failures(spoiled(perfect, row, allowed + 1))
    assert said in missed


def test_a_failed_call_counts_in_the_row_of_replies_that_were_no_answer(
    world: CaseWorld,
) -> None:
    """protects=the bar's last row, "at most 2 of 120", counts a call that
    failed after its attempts together with a reply that was no answer;
    fails_when=two of either kind or of both fail the row, or three pass it
    or are said to miss another row;
    no_claim=the cases taken are of `test`, with no planted line and nothing
    missing, so that three without an answer still meet every other row.
    """
    cases = world.of("test")
    graded = world.graded_by("test", rightly)
    plain = [
        case for case in cases if case["planted"] is None and case["missing"] == []
    ][:3]
    assert len(plain) == 3
    for failed_of_three in ((True, True, True), (True, False, True), (False,) * 3):
        without = {
            case["id"]: grade_case(case, None, call_failed=failed)
            for case, failed in zip(plain, failed_of_three, strict=True)
        }
        two = dict(list(without.items())[:2])
        assert passes(score(cases, {**graded, **two}))
        (missed,) = bar_failures(score(cases, {**graded, **without}))
        assert missed.startswith("3 replies that were no answer or calls that failed")


def test_a_set_that_was_not_reached_does_not_pass(world: CaseWorld) -> None:
    """protects=a run that stopped early is no pass;
    fails_when=cases with no reply are left out of a row's count;
    no_claim=none.
    """
    cases = world.of("test")
    result = score(cases, {})
    assert (result.right, result.right_days, result.no_answer) == (0, 0, 0)
    assert result.missing_not_called == 64
    assert len(bar_failures(result)) == 5
