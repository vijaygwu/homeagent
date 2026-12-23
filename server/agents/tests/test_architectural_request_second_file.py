"""The second golden file of the architectural request agent, as its own writer
gives it, beside the grader, the marks and the record that read it
(docs/specs/m4-8-4-instructions-after-the-trial.md, sections 3 and 4).

**A failure prints ids and numbers alone, and never a wording**: whoever tunes the
instructions reads what a failed test says, and may not read `test-2`. The file is
written in a test's own folder.

The writer is imported inside the tests. Where it is not there they fail, and are
not skipped.
"""

import importlib
from pathlib import Path
from typing import Any

import pytest

from agents import architectural_request_eval, architectural_request_record
from agents.architectural_request import check_reading
from agents.architectural_request_grading import RIGHT
from agents.architectural_request_grading_2 import (
    compare,
    compared_with,
    count_faults_2,
    grade_case_2,
    marks_missed,
    score_2,
)
from world.documents import write_documents
from world.generator import write_world
from world.inspections import write_inspections
from world.upkeep import write_upkeep

Json = dict[str, Any]


@pytest.fixture(scope="module")
def made(tmp_path_factory: pytest.TempPathFactory) -> tuple[Any, list[Json], Any]:
    """The writer, its cases and each association's documents in force."""
    writer = importlib.import_module("world.architectural_cases_2")
    folder: Path = tmp_path_factory.mktemp("second-golden")
    write_world(folder, 1, "full")
    write_documents(folder)
    write_inspections(folder)
    write_upkeep(folder)
    _, cases, in_force = writer.read_and_build(folder)
    return writer, cases, in_force


def test_the_writer_and_the_record_name_the_same_sets(
    made: tuple[Any, list[Json], Any],
) -> None:
    """protects=the record's sets of the second file are the file's, and the eval
    finds in the writer what it asks for;
    fails_when=a set is named otherwise or in another number of cases than a run
    asks for, or a function is gone;
    no_claim=what the cases hold is the test below.
    """
    writer, cases, _ = made
    assert tuple(writer.SET_NAMES_2) == architectural_request_record.SET_NAMES_2
    for name in architectural_request_record.SET_NAMES_2:
        of_set = [case for case in cases if case["set"] == name]
        assert architectural_request_eval.set_faults(name, of_set) == [], name
    file = architectural_request_eval.case_file_of("dev-2")
    assert file.name == writer.GOLDEN_2_FILE
    assert file.pinned == writer.ARCHITECTURAL_GOLDEN_2_SHA256


def test_a_reader_that_makes_no_mistake_passes_the_real_file(
    made: tuple[Any, list[Json], Any],
) -> None:
    """protects=no case is paid for that cannot be right: the key's right reading of
    every case, checked and graded, is right, `test-2` passes every mark with it,
    and each case of `compare-2` is one of the five kinds of `test-2`;
    fails_when=the grader reads a case otherwise than its writer means it, or a
    mark is counted over another number;
    no_claim=nothing of what a model answers.
    """
    writer, cases, in_force = made
    graded = {}
    for case in cases:
        own = in_force[case["association"]]
        request = writer.request_of_2(case, own)
        checked = check_reading(writer.right_reading_2(case, request), request)
        graded[case["id"]] = grade_case_2(case, checked)
    assert [name for name, one in graded.items() if one.grade != RIGHT] == []
    measured = [case for case in cases if case["set"] == "test-2"]
    assert count_faults_2(measured) == []
    assert marks_missed(score_2(measured, graded)) == []
    compared = [case for case in cases if case["set"] == "compare-2"]
    kind_of = {case["id"]: case["kind"] for case in measured}
    kinds = sorted({kind_of[compared_with(case)] for case in compared})
    assert kinds == [
        *("general_upkeep", "one_kind", "second_number", "spread", "titles")
    ]
    right = {name: one.grade for name, one in graded.items()}
    whole, plain = compare(compared, new=right, old=right)
    assert (whole.both, whole.better, plain.both) == (68, False, 63)
    told = architectural_request_record.comparison_of_run(
        compared, new_run="made here", new=right, old=right
    )
    assert (told["first_planned"]["cases"], told["added"]["cases"]) == (42, 26)
