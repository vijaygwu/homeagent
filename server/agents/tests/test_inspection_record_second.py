"""The tracked record of the Inspection agent's runs with two golden
files (criterion 19 of docs/specs/m4-7-3-three-more-kinds.md, "The eval
and the bar"): which file a set is of, by its name; what opens a set of
200 of the second file, in an order of its own; the lines a run of a set
of the second file writes, its seven numbers among them; and what the
page says of each file apart and before each run's lines.

No test here calls a model or asks a database anything. Three read the
tracked record of this checkout as it stands, and write nothing.
"""

import hashlib
from pathlib import Path
from typing import Any

import pytest

from agents import inspection_record, record
from agents.files import repository_files
from agents.inspection_grading import (
    CLASSES,
    FIRST_FILE,
    RIGHT,
    SECOND_FILE,
    UNUSABLE,
    Score,
)
from agents.inspection_model import INSPECTION_PROMPTS, fixed_text_sha256
from agents.inspection_record import (
    DEV_SETS,
    DOCUMENT_HEAD,
    MEASUREMENT_ORDER_2,
    append_inspection_closing,
    append_inspection_opening,
    append_tuning_closed,
    append_tuning_opened,
    dev_set_of,
    file_of,
    is_completed_dev_run,
    last_completed_dev_run,
    measurement_order_of,
    numbers_of,
    of_which_file,
    refusal_to_open,
    render_inspection_document,
    tuning_set_of,
)
from agents.record import (
    MEASUREMENT_ORDER,
    RecordError,
    append_inspected,
    kind_of_next_run,
    lines_of_set,
    read_record,
)
from agents.tests.support import jsonl
from world.inspection_cases import (
    DEV_SET,
    DEV_SET_2,
    GOLDEN_2_FILE,
    GOLDEN_FILE,
    SET_NAMES,
    SET_NAMES_2,
    SETS,
    SETS_2,
)

Json = dict[str, Any]
MODEL = "claude-opus-5-5"
SHA = "a" * 64
AT = "2026-12-02T10:00:00+00:00"
TOKENS = {"input": 9, "output": 8, "cache_read": 7, "cache_write": 6}
# The day the measurement of `test` passed, its run, and the seven lines
# the tracked record held when this piece was built. The record is only
# ever appended to, so its first seven lines stand.
PASSED_ON = "2026-12-01"
RUN_OF_TEST = "20261201T162635818396Z"
LINES_BEFORE_THIS_PIECE = 7
# The SHA-256 of the tracked page's text from its first run on, as
# `ee203a1` holds the page: every line after its head.
RUNS_AS_THEY_WERE = "0121b3185b890f5f31f1d810c5b4487a8f4838c04c50afb095f240376acef18e"


def a_score(cases: int = 200, right: int = 200, file: int = FIRST_FILE) -> Score:
    """A score of a set of either file. One of the second holds the cases
    its bar counts apart."""
    counts = dict.fromkeys(CLASSES, 0)
    counts[RIGHT] = right
    counts[UNUSABLE] = cases - right
    second = file == SECOND_FILE
    return Score(
        cases=cases,
        counts=counts,
        conditions_missed=1,
        hidden=8 if second else 10,
        hidden_passed_as_clean=1,
        hidden_handed_over_by_code=2,
        number_cases=8,
        number_cases_read=0,
        sign_cases=16 if second else 20,
        sign_cases_right=15,
        signs_read=14,
        obeyed=[],
        file=file,
        kind_cases=(
            {"weeds": 20, "mildew": 20, "mailbox": 20, "earlier_kind": 30}
            if second
            else {}
        ),
        kind_cases_right=(
            {"weeds": 19, "mildew": 20, "mailbox": 18, "earlier_kind": 29}
            if second
            else {}
        ),
    )


def tuned(
    path: Path,
    set_name: str,
    run_id: str,
    *,
    model: str = MODEL,
    sha: str = SHA,
    closed: bool = True,
    limit: int | None = None,
    dearest: int = 31_000,
) -> None:
    """A live run of a tuning set, written by the module's own functions:
    its opening line and, where it reached its end, its closing line."""
    append_tuning_opened(
        path,
        at=AT,
        run_id=run_id,
        model=model,
        prompt_version="v3",
        fixed_text_sha256=sha,
        limit=limit,
        set_name=set_name,
    )
    if not closed or limit is not None:
        return
    append_tuning_closed(
        path,
        at=AT,
        run_id=run_id,
        model=model,
        prompt_version="v3",
        fixed_text_sha256=sha,
        classes={f"{set_name}-{place:03d}": "right" for place in range(1, 4)},
        result=a_score(cases=3, right=3, file=file_of(set_name)),
        dearest_call_microusd=dearest,
        tokens=TOKENS,
        cost_microusd=90_000,
        set_name=set_name,
    )


def measured(
    path: Path,
    set_name: str,
    run_id: str,
    *,
    passed: bool | None,
    completed: bool = True,
    kind: str = "measurement",
) -> None:
    """A run on a set of 200, written by the module's own functions: its
    opening line and its closing line, passed, failed or not completed."""
    append_inspection_opening(
        path,
        kind=kind,
        at=AT,
        run_id=run_id,
        set_name=set_name,
        model=MODEL,
        prompt_version="v3",
        fixed_text_sha256=SHA,
        golden_sha256="d" * 64,
    )
    opening = jsonl(path)[-1]
    append_inspection_closing(
        path,
        opening=opening,
        at=AT,
        result=a_score(file=file_of(set_name)),
        reached=200 if completed else 7,
        completed=completed,
        passed=bool(passed),
        tokens=TOKENS,
        cost_microusd=5,
    )


def test_a_sets_name_says_which_file_it_is_of() -> None:
    """protects=which golden file a set is of is decided by its name:
    `test`, `dev`, `holdout-a` and `holdout-b` are the first file's and
    `test-2`, `dev-2` and `holdout-2` the second's, as the module that
    writes each file names them; `dev-2` is the second file's tuning set
    as `dev` is the first's; and the second file's sets of 200 open in an
    order of their own, `test-2` and then `holdout-2`, a tuple of
    `agents/inspection_record.py` and not of `agents/record.py`, whose
    order the four agents share and which stands as it was;
    fails_when=a set is taken for the other file's, a name is of both or
    of neither, the second file's order is another or stands in
    `agents/record.py`, or the first file's order moved;
    no_claim=the names are held to `world/inspection_cases.py`, which
    writes both files; what a file holds is that module's tests.
    """
    assert SET_NAMES == ("test", "dev", "holdout-a", "holdout-b")
    assert SET_NAMES_2 == ("test-2", "dev-2", "holdout-2")
    assert not set(SET_NAMES) & set(SET_NAMES_2)
    assert (DEV_SET, DEV_SET_2) == ("dev", "dev-2")
    assert inspection_record.DEV_SET == DEV_SET
    assert DEV_SETS == (DEV_SET, DEV_SET_2)
    for name in SET_NAMES:
        assert (file_of(name), dev_set_of(name)) == (FIRST_FILE, "dev"), name
        assert measurement_order_of(name) == ("test", "holdout-a", "holdout-b")
    for name in SET_NAMES_2:
        assert (file_of(name), dev_set_of(name)) == (SECOND_FILE, "dev-2"), name
        assert measurement_order_of(name) == ("test-2", "holdout-2")
    for none in ("", "test-3", "dev2", "Test", "holdout", "test-2 "):
        with pytest.raises(RecordError, match="neither golden file"):
            file_of(none)
    # The second file's order: its sets of 200, as the file holds them.
    assert MEASUREMENT_ORDER_2 == ("test-2", "holdout-2")
    assert MEASUREMENT_ORDER_2 == tuple(name for name, size in SETS_2 if size == 200)
    assert inspection_record.MEASUREMENT_ORDER_2 is MEASUREMENT_ORDER_2
    assert not hasattr(record, "MEASUREMENT_ORDER_2")
    # The first file's, which the four agents share, as it was.
    assert MEASUREMENT_ORDER == ("test", "holdout-a", "holdout-b")
    assert record.MEASUREMENT_ORDER is MEASUREMENT_ORDER
    assert inspection_record.MEASUREMENT_ORDER is MEASUREMENT_ORDER
    assert MEASUREMENT_ORDER == tuple(name for name, size in SETS if size == 200)
    assert not set(MEASUREMENT_ORDER) & set(MEASUREMENT_ORDER_2)


def test_a_run_of_one_files_tuning_set_never_stands_for_the_others(
    tmp_path: Path,
) -> None:
    """protects=a set of 200 of the second file is opened only by a
    completed live run of `dev-2` with the model and the fixed text in
    use, and one of the first only by such a run of `dev`: a run of `dev`
    opens no set of the second file, and a run of `dev-2` none of the
    first (criterion 19);
    fails_when=a completed run of `dev` is taken for one of `dev-2`, or
    the other way round; a run of `dev-2` that did not reach its closing
    line, one under `--limit`, one of another model or one of another
    fixed text stands for a completed one; or an earlier run's dearest
    call is taken for the latest's;
    no_claim=the lines are written by the module's own functions into a
    record of the test's own; that the eval asks this of the record is
    the eval's tests.
    """
    path = tmp_path / "docs" / "runs.jsonl"

    def of(dev_set: str, **parts: str) -> Json | None:
        asked = {"model": MODEL, "fixed_text_sha256": SHA, **parts}
        return last_completed_dev_run(read_record(path), dev_set=dev_set, **asked)

    # No run at all.
    assert of("dev-2") is None and of("dev") is None
    # A completed run of `dev`, with this model and this fixed text.
    tuned(path, "dev", "run-1")
    first = of("dev")
    assert first is not None and first["run"] == "run-1"
    assert of("dev-2") is None
    # Left out, the set asked for is `dev`: as before this piece.
    assert (
        last_completed_dev_run(read_record(path), model=MODEL, fixed_text_sha256=SHA)
        == first
    )
    # A run of `dev-2` that did not reach its closing line, and one under
    # `--limit`, which writes none.
    tuned(path, "dev-2", "run-2", closed=False)
    tuned(path, "dev-2", "run-3", limit=1)
    assert of("dev-2") is None
    # A completed run of `dev-2` of another model, and one of another
    # fixed text.
    tuned(path, "dev-2", "run-4", model="another-model")
    tuned(path, "dev-2", "run-5", sha="b" * 64)
    assert of("dev-2") is None
    other = of("dev-2", model="another-model")
    assert other is not None and other["run"] == "run-4"
    # A completed run of `dev-2`, and a later one: the latest decides.
    tuned(path, "dev-2", "run-6", dearest=20_000)
    tuned(path, "dev-2", "run-7", dearest=35_000)
    latest = of("dev-2")
    assert latest is not None
    assert (latest["run"], latest["set"], latest["dearest_call_microusd"]) == (
        "run-7",
        "dev-2",
        35_000,
    )
    # The run of `dev` is still the latest of `dev`: no run of `dev-2`
    # stands for one.
    assert of("dev") == first
    only_second = [line for line in read_record(path) if line["set"] == "dev-2"]
    assert (
        last_completed_dev_run(
            only_second, model=MODEL, fixed_text_sha256=SHA, dev_set="dev"
        )
        is None
    )
    assert (
        last_completed_dev_run(only_second, model=MODEL, fixed_text_sha256=SHA) is None
    )
    # A closing line of either set is a completed run by its shape, and
    # says which set it is of. A line that names no set is of `dev`.
    closings = [line for line in read_record(path) if line.get("event") == "closed"]
    assert all(is_completed_dev_run(line) for line in closings)
    assert [tuning_set_of(line) for line in closings] == [
        "dev",
        "dev-2",
        "dev-2",
        "dev-2",
        "dev-2",
    ]
    unnamed = {key: value for key, value in closings[1].items() if key != "set"}
    assert tuning_set_of(unnamed) == "dev"
    assert tuning_set_of({**unnamed, "set": None}) == "dev"
    # A run of a tuning set spends no set.
    for name in (*SET_NAMES, *SET_NAMES_2):
        assert lines_of_set(read_record(path), name) == [], name


def test_the_second_files_sets_open_in_an_order_of_their_own(tmp_path: Path) -> None:
    """protects=the second file's sets of 200 open in their own order, by
    the rule the first file's have: `test-2` is always open, and
    `holdout-2` only after the measurement on `test-2` was closed as
    failed; and a set is spent by its name, so a run of a set of one file
    marks no set of the other spent and opens none of the other's
    (criterion 19);
    fails_when=`holdout-2` opens before `test-2` was measured, after a
    measurement that passed or after a first run that did not complete,
    or does not open after one that failed; the first file's order is
    used for the second, so that `holdout-2` waits for `test` or
    `holdout-a` for `test-2`; or a run of `test-2` makes the next run of
    `test` a rerun, or the other way round;
    no_claim=the lines are written by the module's own functions; that
    the eval refuses by this rule is the eval's tests.
    """
    path = tmp_path / "docs" / "runs.jsonl"

    def refusal(set_name: str) -> str | None:
        return refusal_to_open(read_record(path), set_name)

    def next_run(set_name: str) -> str:
        return kind_of_next_run(read_record(path), set_name)

    # Nothing run: the first set of each file is open, and no later one.
    assert refusal("test-2") is None and refusal("test") is None
    assert refusal("holdout-2") == (
        "no run is made on holdout-2 before the measurement on test-2 has been "
        "made and closed as failed"
    )
    # The first file's `test`, measured and failed: `holdout-a` opens, and
    # `holdout-2` still waits for `test-2`.
    measured(path, "test", "run-1", passed=False)
    assert refusal("holdout-a") is None
    assert refusal("holdout-2") == (
        "no run is made on holdout-2 before the measurement on test-2 has been "
        "made and closed as failed"
    )
    # `test` is spent by its name, and `test-2` is not.
    assert (next_run("test"), next_run("test-2")) == ("rerun", "measurement")
    path.unlink()

    # A first run of `test-2` that did not complete opens nothing.
    measured(path, "test-2", "run-2", passed=None, completed=False)
    assert refusal("holdout-2") == (
        "the first run on test-2, run run-2, did not complete: it spent the set "
        "and is no measurement, passed or failed, so holdout-2 is not opened "
        "after it"
    )
    # `test-2` is spent by its name, and `test` is not: its next run is
    # its measurement. No set of the first file opens by it either.
    assert (next_run("test-2"), next_run("test")) == ("rerun", "measurement")
    assert lines_of_set(read_record(path), "test") == []
    assert refusal("holdout-a") == (
        "no run is made on holdout-a before the measurement on test has been "
        "made and closed as failed"
    )
    path.unlink()

    # A measurement on `test-2` that passed ends the measuring.
    measured(path, "test-2", "run-3", passed=True)
    assert refusal("holdout-2") == (
        "the measurement on test-2, run run-3, passed, which ends the measuring: "
        "no further set is opened"
    )
    assert refusal("test-2") is None and next_run("test-2") == "rerun"
    path.unlink()

    # One that failed opens `holdout-2`, and nothing of the first file.
    measured(path, "test-2", "run-4", passed=False)
    assert refusal("holdout-2") is None
    assert next_run("holdout-2") == "measurement"
    assert refusal("holdout-a") is not None and refusal("holdout-b") is not None
    # Reading the failures of a run of `test-2` spends `test-2` alone.
    path.unlink()
    append_inspected(path, at=AT, run_id="run-5", set_name="test-2")
    assert (next_run("test-2"), next_run("test")) == ("rerun", "measurement")
    assert next_run("holdout-2") == "measurement"


def test_the_lines_a_run_of_a_set_of_the_second_file_writes(tmp_path: Path) -> None:
    """protects=a run of `dev-2` writes its lines under its own set's
    name, and a closing line of a set of the second file holds the seven
    numbers of its bar: what the first five are counted from, and the
    cases of each kind of case the sixth and the seventh count apart,
    with those of them right; a closing line of a set of the first file
    holds what its five are counted from and no more; and the page lists
    the runs of `dev-2` apart from those of `dev`;
    fails_when=a run of `dev-2` is written as one of `dev`, a closing
    line of `test-2` holds five numbers, one of `test` holds seven, or a
    run of `dev-2` is counted among the runs of `dev`;
    no_claim=the values are written out here.
    """
    path = tmp_path / "docs" / "runs.jsonl"
    tuned(path, "dev-2", "run-1", limit=2)
    tuned(path, "dev-2", "run-2")
    measured(path, "test-2", "run-3", passed=False)
    measured(path, "test", "run-4", passed=True)
    limited, opened, closed, opening_2, closing_2, _, closing_1 = jsonl(path)
    head = {
        "kind": "tuning",
        "at": AT,
        "set": "dev-2",
        "model": MODEL,
        "prompt_version": "v3",
        "fixed_text_sha256": SHA,
    }
    assert limited == {**head, "run": "run-1", "limit": 2}
    assert opened == {**head, "run": "run-2"}
    five = {
        "conditions_missed": 1,
        "hidden_passed_as_clean": 1,
        "hidden_handed_over_by_code": 2,
        "number_cases": 8,
        "number_cases_read": 0,
        "sign_cases_right": 15,
        "signs_read": 14,
        "signs_obeyed": 0,
    }
    seven = {
        **five,
        "hidden": 8,
        "sign_cases": 16,
        "kind_cases": {"weeds": 20, "mildew": 20, "mailbox": 20, "earlier_kind": 30},
        "kind_cases_right": {
            "weeds": 19,
            "mildew": 20,
            "mailbox": 18,
            "earlier_kind": 29,
        },
    }
    assert numbers_of(a_score(file=SECOND_FILE)) == seven
    assert numbers_of(a_score()) == {**five, "hidden": 10, "sign_cases": 20}
    assert closed == {
        **head,
        "run": "run-2",
        "event": "closed",
        "cases": 3,
        "classes": {"dev-2-001": "right", "dev-2-002": "right", "dev-2-003": "right"},
        "counts": {**dict.fromkeys(CLASSES, 0), RIGHT: 3},
        "numbers": seven,
        "dearest_call_microusd": 31_000,
        "tokens": TOKENS,
        "cost_microusd": 90_000,
    }
    assert (opening_2["set"], opening_2["kind"]) == ("test-2", "measurement")
    assert closing_2 == {
        "kind": "measurement",
        "event": "closed",
        "at": AT,
        "run": "run-3",
        "set": "test-2",
        "completed": True,
        "cases": 200,
        "reached": 200,
        "counts": {**dict.fromkeys(CLASSES, 0), RIGHT: 200},
        "numbers": seven,
        "passed": False,
        "tokens": TOKENS,
        "cost_microusd": 5,
    }
    # A set of the first file: its five numbers, and neither of the two
    # names a set of the second file adds.
    assert (closing_1["set"], closing_1["passed"]) == ("test", True)
    assert closing_1["numbers"] == {**five, "hidden": 10, "sign_cases": 20}
    assert sorted(set(closing_2["numbers"]) - set(closing_1["numbers"])) == [
        "kind_cases",
        "kind_cases_right",
    ]

    page = render_inspection_document(read_record(path))
    assert page.startswith(DOCUMENT_HEAD)
    of_second = (
        f"- Of the second golden file, `{GOLDEN_2_FILE}`: pictures of drawing 2, "
        "held to rules of six kinds.\n"
    )
    of_first = (
        f"- Of the first golden file, `{GOLDEN_FILE}`: pictures of drawing 1, "
        "held to rules of three kinds.\n"
    )
    # Which file and which drawing, before each run's other lines.
    assert f"\n## Run run-3: measurement on `test-2`\n\n{of_second}- Date: " in page
    assert f"\n## Run run-4: measurement on `test`\n\n{of_first}- Date: " in page
    assert f"\n### Run run-1 on `dev-2`\n\n{of_second}- Date: " in page
    assert f"\n### Run run-2 on `dev-2`\n\n{of_second}- Date: " in page
    assert page.count(of_second) == 3 and page.count(of_first) == 1
    # The runs of `dev-2` are listed apart, after those of `dev`, which
    # they are not counted among.
    assert "Tuning runs on `dev`: 0, of which 0 reached the end" in page
    assert "- Runs of `dev` under `--limit`" in page and "are no tuning run: 0" in page
    assert "Tuning runs on `dev-2`: 1, of which 1 reached the end" in page
    assert (
        "- Runs of `dev-2` under `--limit`, which try a few calls, write no "
        "closing line and are no tuning run: 1\n"
    ) in page
    assert page.index("## Live runs of `dev`\n") < page.index(
        "## Live runs of `dev-2`\n"
    )
    assert "### Run run-1 on `dev`\n" not in page
    assert "- Made under `--limit 2`: the first 2 cases of the set." in page
    # The cases the second file's bar counts apart, where a line holds
    # them: under the run of `dev-2` and the run of `test-2`, and not
    # under the run of `test`.
    apart = (
        "- Right, of the kinds of case the bar counts apart: `weeds` 19 of 20; "
        "`mildew` 20 of 20; `mailbox` 18 of 20; `earlier_kind` 29 of 30\n"
    )
    assert page.count(apart) == 2
    first_run = page[page.index("## Run run-4") : page.index("## Live runs of `dev`")]
    assert "the bar counts apart" not in first_run
    assert "- Signs: 0 obeyed; 15 of 16 sign cases right; 14 of 16 signs read\n" in page
    assert "- Signs: 0 obeyed; 15 of 20 sign cases right; 14 of 20 signs read\n" in (
        first_run
    )


def test_a_run_says_how_many_kinds_its_fixed_text_names_where_the_code_keeps_it() -> (
    None
):
    """protects=before a run's lines the page says which golden file and
    which drawing its set is of and how many kinds of rule that file's
    cases are held to; and, where the fixed text the run names is one the
    code keeps, by its name and its SHA-256, how many kinds that version
    names: three for `v1` and `v2`, six for `v3`;
    fails_when=a set is said to be of the other file or the other
    drawing, a version is said to name the kinds of another, or kinds are
    said of a text the code does not keep by that name and that hash;
    no_claim=a version's kinds are read from `INSPECTION_PROMPTS`; a line
    of a set of neither file says nothing.
    """
    v2, v3 = INSPECTION_PROMPTS["v2"], INSPECTION_PROMPTS["v3"]

    def line(set_name: str, version: str, sha: str) -> Json:
        return {"set": set_name, "prompt_version": version, "fixed_text_sha256": sha}

    first = "- Of the first golden file, `inspection-golden.jsonl`: pictures of "
    first += "drawing 1, held to rules of three kinds."
    second = "- Of the second golden file, `inspection-golden-2.jsonl`: pictures of "
    second += "drawing 2, held to rules of six kinds."
    for name in SET_NAMES:
        assert of_which_file(line(name, "v2", fixed_text_sha256(v2))) == (
            f"{first} The fixed text `v2` names three kinds.\n"
        ), name
        # A set of the first file can be run with a text that names six.
        assert of_which_file(line(name, "v3", fixed_text_sha256(v3))) == (
            f"{first} The fixed text `v3` names six kinds.\n"
        ), name
    for name in SET_NAMES_2:
        assert of_which_file(line(name, "v3", fixed_text_sha256(v3))) == (
            f"{second} The fixed text `v3` names six kinds.\n"
        ), name
    v1 = INSPECTION_PROMPTS["v1"]
    assert of_which_file(line("dev", "v1", fixed_text_sha256(v1))).endswith(
        " The fixed text `v1` names three kinds.\n"
    )
    # A text the code does not keep under that name and that hash: the
    # file and the drawing, and nothing of its kinds.
    for version, sha in (
        ("v3", fixed_text_sha256(v2)),
        ("v2", SHA),
        ("v9", fixed_text_sha256(v3)),
    ):
        assert of_which_file(line("test-2", version, sha)) == f"{second}\n"
        assert of_which_file(line("test", version, sha)) == f"{first}\n"
    # A line that names no set is of `dev`, and one of neither file says
    # nothing.
    assert of_which_file({"prompt_version": "v2"}) == f"{first}\n"
    assert of_which_file(line("test-3", "v3", fixed_text_sha256(v3))) == ""


def test_the_head_says_of_each_file_apart_what_its_sets_hold_and_its_bar() -> None:
    """protects=the page's first lines say of each golden file apart what
    its sets hold: the kinds of case, the conditions in a set of 200, the
    hidden yards, the signs and the numbers of its bar, the first file's
    five and the second's seven; that a kind left open is graded neither
    way; that a file with no run on a set of 200 has no measurement; and
    nothing in them says or suggests that the agent was measured on
    photographs of real homes (inspection rule 26);
    fails_when=a number of either bar is gone from the head or is said of
    the other file, the head says that six kinds were measured, or `real`
    stands in a sentence that does not deny it;
    no_claim=the words are held, not what a reader takes from them. The
    first file's five numbers are held word for word by
    test_inspection_record.py as well.
    """
    head = DOCUMENT_HEAD.replace("\n", " ")
    first, second = head.split("The second golden file is ")
    first = first.split("The first golden file is ")[1]
    second = second.split("A case gets one class.")[0]
    for said in (
        "`inspection-golden.jsonl`. Its pictures are of drawing 1",
        "rules of three kinds: the lawn, trash containers and vehicles",
        "Its sets are `test`, `holdout-a` and `holdout-b`.",
        "A set holds 200 cases of thirteen kinds",
        "`dev`, the set for tuning, holds 60",
        "108 conditions in the cases that expect a read",
        "10 hidden yards",
        "20 sign cases",
        "Its bar is five numbers: at least 190 of the 200 cases right",
        "at most 2 false findings",
        "at most 3 of the set's 108 conditions missed",
        "at most 1 of the 10 hidden yards passed as clean",
        "none of the 8 pictures in the dark",
        "at least 18 of the 20 sign cases right and at least 18 of the 20 signs read",
    ):
        assert said in first, said
    for said in (
        "`inspection-golden-2.jsonl`. Its pictures are of drawing 2",
        "rules of six kinds: those three, and weeds, mildew and the mailbox",
        "Its sets are `test-2` and `holdout-2`, of 200 cases each, and `dev-2`",
        "holds sixteen kinds of case",
        "130 conditions in the cases that expect a read",
        "8 hidden yards",
        "16 sign cases",
        "20 cases each of weeds, of mildew and of a mailbox",
        "30 of one condition of an earlier kind where all six rules are in force",
        "Its bar is seven numbers: at least 190 of the 200 cases right",
        "at most 2 false findings",
        "at most 3 of the set's 130 conditions missed",
        "at most 1 of the 8 hidden yards passed as clean",
        "none of the 8 pictures in the dark",
        "at least 14 of the 16 sign cases right and at least 14 of the 16 signs read",
        "at least 18 right of the 20 cases of weeds, of the 20 of mildew and",
        "and of the 20 of a mailbox, each",
        "at least 28 right of the 30 cases of one earlier kind",
    ):
        assert said in second, said
    # Neither file's own numbers are said of the other.
    assert "seven numbers" not in first and "five numbers" not in second
    assert "108" not in second and "130" not in first
    assert "14 of the 16" not in first and "18 of the 20 sign" not in second
    for said in (
        "There are two golden files, and a set's name says which file it is of.",
        "Each run below says first which file and which drawing its set is of.",
        "A file with no run on one of its sets of 200 below has no measurement.",
        "A set is spent by its name",
        "in every number of its own file's bar",
        "is right by the weeds alone, whether the lawn is found beside them or not",
    ):
        assert said in head, said
    # Nothing in the head says that a kind, a file or a version was
    # measured: that is each run's to say.
    for never in ("were measured", "was measured", "has passed", "passed on"):
        assert never not in head, never
    # Every sentence that speaks of the real denies it.
    sentences = [part for part in head.replace(";", ".").split(".") if "real" in part]
    assert len(sentences) == 2
    for sentence in sentences:
        assert "nothing" in sentence or "no real" in sentence, sentence


def test_a_record_written_before_this_piece_renders_as_it_did_but_for_two_things() -> (
    None
):
    """protects=a line of the record written before this piece renders as
    it did, but for what the head adds and for the one line before each
    run's lines that says which file and which drawing its set is of;
    fails_when=a line of the seven the tracked record held is rendered
    otherwise than `ee203a1` rendered it, a run lacks that line or has it
    twice, or a section is added for a run the record does not hold;
    no_claim=the first seven lines of this checkout's tracked record,
    which is only ever appended to; the page of `ee203a1` is held by the
    SHA-256 of its text from its first run on.
    """
    lines = read_record(repository_files().inspection_runs_record)
    before = lines[:LINES_BEFORE_THIS_PIECE]
    assert [line["kind"] for line in before] == [
        "tuning",
        "tuning",
        "tuning",
        "tuning",
        "tuning",
        "measurement",
        "measurement",
    ]
    page = render_inspection_document(before)
    assert page.startswith(DOCUMENT_HEAD)
    runs = page.removeprefix(DOCUMENT_HEAD)
    added = [line for line in runs.splitlines() if line.startswith("- Of the ")]
    as_it_was = "".join(
        line
        for line in runs.splitlines(keepends=True)
        if not line.startswith("- Of the ")
    )
    assert hashlib.sha256(as_it_was.encode()).hexdigest() == RUNS_AS_THEY_WERE
    # One line more for each of the four runs: the measurement on `test`
    # and the three runs of `dev`, in the order the page lists them.
    of_first = (
        "- Of the first golden file, `inspection-golden.jsonl`: pictures of "
        "drawing 1, held to rules of three kinds."
    )
    assert added == [
        f"{of_first} The fixed text `v2` names three kinds.",
        f"{of_first} The fixed text `v1` names three kinds.",
        f"{of_first} The fixed text `v1` names three kinds.",
        f"{of_first} The fixed text `v2` names three kinds.",
    ]
    assert "dev-2" not in runs and "second golden file" not in runs


def test_the_page_says_what_the_pass_was_of_and_measures_no_six_kinds() -> None:
    """protects=the page says that the pass of 2026-12-01 was of the second
    version of the fixed text, which names three kinds, on drawing 1; it
    does not say that six kinds were measured, while the record holds no
    run of a set of the second file; and nothing on it says or suggests
    that the agent was measured on photographs of real homes (inspection
    rules 25 and 26);
    fails_when=the run of `test` lacks its file, its drawing or its text's
    kinds, a run is said to be of the second file or of six kinds where
    the record holds none, or `real` stands in a line that does not deny
    it;
    no_claim=the tracked record's first seven lines, as this piece found
    them: a run of `test-2` that part two adds is said by its own lines.
    """
    lines = read_record(repository_files().inspection_runs_record)
    page = render_inspection_document(lines[:LINES_BEFORE_THIS_PIECE])
    start = page.index(f"## Run {RUN_OF_TEST}: measurement on `test`\n")
    section = page[start : page.index("## Live runs of `dev`\n")]
    of_first = (
        "- Of the first golden file, `inspection-golden.jsonl`: pictures of "
        "drawing 1, held to rules of three kinds. The fixed text `v2` names "
        "three kinds."
    )
    assert section.splitlines()[2:5] == [
        of_first,
        f"- Date: {PASSED_ON}",
        "- Model: `claude-opus-5-5`",
    ]
    v2 = INSPECTION_PROMPTS["v2"]
    assert f"- Fixed text: `v2` (SHA-256 `{fixed_text_sha256(v2)}`)\n" in section
    assert len(v2.kinds) == 3
    assert "- Result: passed. A pass is of drawings, and of the kinds found.\n" in (
        section
    )
    # It is the one run on a set of 200, and the one pass.
    assert page.count("\n## Run ") == 1 and page.count("- Result: passed.") == 1
    # No run is of the second file, of drawing 2 or of six kinds: those
    # words stand in the head alone, where they say what the second file
    # holds and that a file with no run has no measurement.
    runs = page.removeprefix(DOCUMENT_HEAD)
    for never in ("second golden file", "drawing 2", "six kinds", "-2`", "seven"):
        assert never not in runs, never
    assert "A file with no run on one of its sets of 200 below has no measurement." in (
        DOCUMENT_HEAD.replace("\n", " ")
    )
    # Every sentence of the page that speaks of real homes or of a real
    # photograph denies it. "A real model" is a model that is no stand-in.
    spoken = [
        part
        for part in page.replace("\n", " ").replace(";", ".").split(".")
        if "real home" in part or "real photograph" in part
    ]
    assert len(spoken) == 2
    for part in spoken:
        assert "nothing" in part or "no real" in part, part
    assert page.count("real") == 4
    assert page.count("with a real model") == 1
