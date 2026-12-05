"""A violation's course, its two activities and the follower on a Temporal
server of the tests' own (docs/specs/s3-a-violation-followed.md, "The
workflow" and "The worker"): what a course does with what a look gives,
what the follower starts and prints, what a stop leaves, and what the
workflow's file imports.

No test here asks for a database, and none commits: the functions the
activities call, and the one that gives the violations to follow, are the
test's own, which keep what they were handed and give what the test
scripted. The tests that run a course with the product's own functions
stand in the file beside this one.

The server is started once for this file, from the image's own binary,
with `a_server`. Each test is a plain function that runs its coroutine
in an event loop of its own and connects a client of its own in it, and
ends every worker it started before that loop is closed. No test sleeps,
but to wait on its own server for a state it names, with a limit.
"""

import ast
import asyncio
import datetime
import json
import sys
import threading
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar
from uuid import UUID, uuid4

import pytest
from django.core.management.base import CommandError
from django.db import OperationalError
from temporalio.client import (
    Client,
    WorkflowExecutionStatus,
    WorkflowHistory,
)
from temporalio.service import RPCError, RPCStatusCode
from temporalio.worker import Replayer
from temporalio.workflow import NondeterminismError

from agents import follow, violation_course
from agents.follow import Look, Proposing
from agents.follow_temporal import (
    COURSES_WORKER_NOT_STARTED,
    COURSES_WORKER_RAISED,
    COURSES_WORKER_STOPPED,
    NOT_FOLLOWING,
    Follower,
    Said,
    course_id_of,
    courses_queue_of,
    look_activity,
    printed_id,
    propose_activity,
)
from agents.tests import violation_course_first as first_stage
from agents.tests.follow_support import (
    NOON,
    Following,
    Looks,
    Proposes,
    end_course,
    ended_with,
    events_of,
    following,
    history_of,
    kinds_of,
    looked,
    play_following,
    runs,
    status_of,
    steps_of,
    texts_of,
)
from agents.tests.test_work_temporal import (
    has_a_schedule,
    payloads_of,
    started,
)
from agents.tests.violation_course_changed import ProposesWithNoPatch
from agents.tests.work_support import LIMIT, NEVER_DUE, a_server, until
from agents.violation_course import (
    LOOK_TIMEOUT,
    LOST_WAIT,
    WORKFLOW,
    ViolationCourse,
)
from agents.work import Work
from agents.work_temporal import STOPPING

Json = dict[str, Any]
SERVER = Path(__file__).resolve().parents[2]
# The recorded histories of a course, which a test replays. They stand in
# a folder of their own: S2's test replays every file of `histories/`
# itself as a pass.
COURSES = Path(__file__).resolve().parent / "histories" / "courses"
# A made-up person's name, which must turn up in no history.
#
# Why no needle of this file can stand in a history or in a worker's
# output by chance. What is searched for there, as part of a text, is
# this name, each of its three parts, `Marisol`, `Okonkwo` and
# `Devereux`, and the sentence `no code of a look`. What changes from one
# run to the next in a history is a time, a number or an id (`texts_of`
# of follow_support.py), and in a worker's output a violation's or a
# company's id: digits, the letters `a` to `f`, hyphens, and in a time
# `T` and `Z`, each between digits. Every needle holds two letters side
# by side of which one comes after `f`, `ar`, `ko`, `ev` and `no` among
# them, and a capital or a space besides, which no id holds; so none of
# them is in a time, a number or an id, and where one is found it was
# written there.
A_NAME = "Marisol Okonkwo-Devereux"


@pytest.fixture(scope="module")
def server() -> Iterator[str]:
    """A Temporal server for this file's tests, started once from the
    image's own binary, with no download: its address."""
    yield from a_server()


async def started_by_the_test(
    client: Client, found: Following, violation: object, *more: Any
) -> None:
    """Start a course as the follower starts one, with what the test
    hands it beside the id."""
    await client.start_workflow(
        WORKFLOW,
        args=[str(violation), *more],
        id=course_id_of(violation),
        task_queue=found.queue,
    )


# --- The workflow's file (worker rule 9) ---------------------------------------------


def imported_by(file: str) -> set[str]:
    """Every module a file of the server imports, by any form of import,
    at its top or inside a function, by its whole name."""
    tree = ast.parse((SERVER / file).read_text())
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            # A relative import would be of this project.
            assert node.level == 0 and node.module is not None
            imported.add(node.module)
    return imported


@pytest.mark.parametrize(
    "file", ["agents/violation_course.py", "agents/tests/violation_course_first.py"]
)
def test_the_courses_file_imports_temporalio_and_the_standard_library_alone(
    file: str,
) -> None:
    """protects=the file a course's sandbox imports anew for every run
    brings in nothing of Django or of this project, and neither does the
    first stage's workflow, which a test's worker runs (the spec's "The
    workflow"; worker rule 9);
    fails_when=`agents/violation_course.py` or
    `agents/tests/violation_course_first.py` imports a module that is
    neither `temporalio` nor of the standard library, by any form of
    import, at its top or inside a function; or the test's changed copy
    imports anything of this project but the workflow's own file;
    no_claim=the files are read by their syntax; a module that is
    imported by its name as a text is not seen. That
    `agents/__init__.py` holds a docstring alone is S2's test.
    """
    imported = {name.split(".")[0] for name in imported_by(file)}
    assert imported == {"math", "datetime", "typing", "temporalio"}
    assert imported - {"temporalio"} <= sys.stdlib_module_names
    # The changed copy, for the replay that fails: the workflow's own
    # file and nothing else of the project.
    changed = imported_by("agents/tests/violation_course_changed.py")
    of_the_project = {
        name
        for name in changed
        if name.split(".")[0] not in sys.stdlib_module_names
        and name.split(".")[0] != "temporalio"
    }
    assert of_the_project == {"agents.violation_course"}


def test_the_course_names_the_looks_own_codes_and_its_longest_wait() -> None:
    """protects=the codes a course acts on and the longest wait, which
    its file names a second time since it may import nothing of the
    project, are those of the look (the spec's "The workflow");
    fails_when=the three codes that end a course, their order,
    `seen_again`, `lost` or `LONGEST_WAIT` of
    `agents/violation_course.py` differ from those of
    `agents/follow.py`, the look's timeout is not 300 seconds, the wait
    after a lost look not an hour, or the longest wait not seven days;
    the two activities' names and ids or the patch's id are not the
    spec's; or the first stage's file names one of them otherwise;
    no_claim=the names alone; what a course does with them is held by
    the tests with a server.
    """
    assert violation_course.ENDS == follow.ENDS == ("not_found", "closed", "no_notice")
    assert violation_course.SEEN_AGAIN == follow.SEEN_AGAIN == "seen_again"
    assert violation_course.LOST == follow.LOST == "lost"
    assert violation_course.LONGEST_WAIT == follow.LONGEST_WAIT == 604_800
    assert (LOOK_TIMEOUT, LOST_WAIT) == (300, 3_600)
    assert (violation_course.WORKFLOW, violation_course.LOOK) == (
        "ViolationCourse",
        "look_at_violation",
    )
    assert (violation_course.LOOK_ID, violation_course.PROPOSE_ID) == (
        "look",
        "propose",
    )
    assert violation_course.PROPOSE == "propose_violation_notice"
    assert violation_course.PATCH == "proposes-a-notice"
    # The first stage's file, which a test's worker runs, names the same.
    for name in ("WORKFLOW", "LOOK", "LOOK_ID", "ENDS", "LOST", "LONGEST_WAIT"):
        assert getattr(first_stage, name) == getattr(violation_course, name), name


def test_what_is_not_in_range_is_read_as_its_default_and_no_look_as_lost() -> None:
    """protects=a course that is handed anything, by Temporal's UI among
    it, still gives each look five minutes and waits an hour after a lost
    one, and a result that is no look is `lost` (the spec's "The
    workflow");
    fails_when=`timeout_of` gives another value than 300 for what is not
    a number from 1 to 3,600, or does not give such a number back;
    `lost_wait_of` gives another value than 3,600 for what is not a whole
    number from 1 to 604,800, or does not give such a number back; or
    `looked` takes for a look what is not a list of a text and a whole
    number from 1 to 604,800;
    no_claim=the three functions alone.
    """
    no_timeout: list[Any] = [None, "60", True, False, 0, 0.5, -1, 3_601, [60], {"a": 1}]
    for odd in no_timeout:
        assert violation_course.timeout_of(odd) == LOOK_TIMEOUT, odd
    for not_finite in (float("nan"), float("inf"), float("-inf")):
        assert violation_course.timeout_of(not_finite) == LOOK_TIMEOUT
    for good in (1, 1.5, 300, 3_600):
        assert violation_course.timeout_of(good) == good

    no_wait: list[Any] = [None, "60", True, False, 0, -1, 1.5, 60.0, 604_801, [60]]
    for odd in no_wait:
        assert violation_course.lost_wait_of(odd) == LOST_WAIT, odd
    for whole in (1, 2, 3_600, 604_800):
        assert violation_course.lost_wait_of(whole) == whole

    assert violation_course.looked(["seen_again", 1]) == ("seen_again", 1)
    assert violation_course.looked(["closed", 604_800]) == ("closed", 604_800)
    no_look: list[Any] = [
        None,
        "closed",
        ["closed"],
        ["closed", 1, 2],
        ("closed", 1),
        [1, 1],
        ["closed", "1"],
        ["closed", 1.0],
        ["closed", True],
        ["closed", 0],
        ["closed", 604_801],
        {"code": "closed", "seconds": 1},
    ]
    for odd in no_look:
        assert violation_course.looked(odd) == ("lost", 1), odd


# --- The recorded histories (worker rule 9) ------------------------------------------


def recorded_courses() -> list[Path]:
    """Every recorded history of a course, by its file's name."""
    return sorted(COURSES.glob("*.json"))


def results_of(history: Json) -> list[Any]:
    """What each activity of a course returned, in order, as its history
    holds it."""
    return [
        payloads_of(done)[0] for done in events_of(history, "ACTIVITY_TASK_COMPLETED")
    ]


def patches_of(history: Json) -> list[Any]:
    """What each marker of a patch holds in a history, as the SDK writes
    it: the marker `core_patch`, whose one detail, `patch-data`, is one
    payload."""
    held: list[Any] = []
    for marker in events_of(history, "MARKER_RECORDED"):
        assert marker["markerName"] == "core_patch"
        assert set(marker["details"]) == {"patch-data"}
        (payload,) = payloads_of(marker["details"])
        held.append(payload)
    return held


def change_versions_of(history: Json) -> list[Any]:
    """Each upsert of a search attribute a history holds, as the names
    and the values it sets: the SDK writes one for a patch."""
    return [
        {
            name: payloads_of(value)[0]
            for name, value in upsert["searchAttributes"]["indexedFields"].items()
        }
        for upsert in events_of(history, "UPSERT_WORKFLOW_SEARCH_ATTRIBUTES")
    ]


def test_every_recorded_course_replays_against_the_workflow() -> None:
    """protects=a change to a course's steps that a running course could
    not live through is seen before it is merged: the workflow is held
    to every history that was recorded of it (criterion 10; worker rule
    9);
    fails_when=the folder of the courses' histories does not hold
    `violation-course-v1.json`, a file of it is no history of
    `ViolationCourse`, the first is not a course whose look was made
    twice with a wait between, each look an activity `look_at_violation`
    under the id `look` that is tried once, or the SDK's replay of any of
    them against the workflow reports a failure;
    no_claim=a replay holds which activities a course executes, by type
    and id, and that it waits, and nothing of their arguments or of how
    long. It needs no server. S2's test replays the files of
    `histories/` itself and not of this folder.
    """
    files = recorded_courses()
    assert [path.name for path in files][:2] == [
        "violation-course-v1.json",
        "violation-course-v2.json",
    ]
    first = json.loads(files[0].read_text())
    assert steps_of(first) == ["look", "wait 1s", "look"]
    scheduled = events_of(first, "ACTIVITY_TASK_SCHEDULED")
    assert {step["activityType"]["name"] for step in scheduled} == {"look_at_violation"}
    assert {step["retryPolicy"]["maximumAttempts"] for step in scheduled} == {1}
    assert {step["startToCloseTimeout"] for step in scheduled} == {"300s"}
    # A look that gave `seen_again`, and then one that gave `closed`.
    assert results_of(first) == [["seen_again", 1], ["closed", 1]]
    assert "MARKER_RECORDED" not in kinds_of(first)

    # The second: a look that gave `seen_again`, the proposing behind its
    # patch, a look that gave `notice_waits`, and one that gave `closed`.
    second = json.loads(files[1].read_text())
    assert steps_of(second) == ["look", "propose", "wait 1s", "look", "wait 1s", "look"]
    assert results_of(second) == [
        ["seen_again", 1],
        "proposed",
        ["notice_waits", 1],
        ["closed", 1],
    ]
    assert [
        step["activityType"]["name"]
        for step in events_of(second, "ACTIVITY_TASK_SCHEDULED")
    ] == [
        "look_at_violation",
        "propose_violation_notice",
        "look_at_violation",
        "look_at_violation",
    ]
    assert patches_of(second) == [{"id": "proposes-a-notice", "deprecated": False}]
    # The marker stands before the proposing it guards.
    kinds = kinds_of(second)
    assert kinds.index("MARKER_RECORDED") < kinds.index(
        "ACTIVITY_TASK_SCHEDULED", kinds.index("ACTIVITY_TASK_COMPLETED")
    )

    async def scene() -> None:
        for path in files:
            history = WorkflowHistory.from_json(path.stem, path.read_text())
            started_as = history.events[0].workflow_execution_started_event_attributes
            assert started_as.workflow_type.name == WORKFLOW, path.name
            await Replayer(workflows=[ViolationCourse]).replay_workflow(history)

    play_following(scene)


def test_the_first_stages_workflow_is_the_code_before_the_change() -> None:
    """protects=the workflow a test's worker runs as "the code before
    the change" is that code: it asks no patch and proposes nothing, the
    history recorded of the first stage replays against it, and the
    history recorded after the change does not (criterion 10; the spec's
    "The two stages");
    fails_when=`agents/tests/violation_course_first.py` names
    `patched` or a second activity, is registered under another type
    than `ViolationCourse`, does not replay `violation-course-v1.json`,
    or replays `violation-course-v2.json`, which holds the proposing,
    without the SDK's error of a workflow that is not what its history
    holds;
    no_claim=the file is the builder's copy of the workflow as the first
    stage's commit had it; that it is that commit's code character by
    character is read with git and held by no test.
    """
    source = (SERVER / "agents" / "tests" / "violation_course_first.py").read_text()
    code = "\n".join(
        line for line in source.split('"""', 2)[2].splitlines() if "#" not in line
    )
    assert "patched" not in code and "propose" not in code.lower()
    assert code.count("execute_activity") == 1
    assert first_stage.WORKFLOW == "ViolationCourse"

    async def scene() -> None:
        v1, v2 = (
            WorkflowHistory.from_json(path.stem, path.read_text())
            for path in recorded_courses()[:2]
        )
        await Replayer(workflows=[first_stage.ViolationCourse]).replay_workflow(v1)
        with pytest.raises(NondeterminismError):
            await Replayer(workflows=[first_stage.ViolationCourse]).replay_workflow(v2)

    play_following(scene)


def test_a_course_that_proposes_with_no_patch_does_not_replay_the_first_history() -> (
    None
):
    """protects=the replay is a check that can fail, and the patch is
    what lets a running course live through the change: the course with
    the proposing added and no patch asked is refused by the history of
    the first stage (criterion 10);
    fails_when=a workflow registered as `ViolationCourse` that proposes
    after every look that gives `seen_again`, with no patch, replays
    `violation-course-v1.json` without the SDK's error of a workflow
    that is not what its history holds;
    no_claim=the changed workflow is the tests' own, in
    `violation_course_changed.py`; the same change was made to the real
    file in a copy, which the progress file records.
    """
    path = COURSES / "violation-course-v1.json"

    async def scene() -> None:
        history = WorkflowHistory.from_json(path.stem, path.read_text())
        with pytest.raises(NondeterminismError):
            await Replayer(workflows=[ProposesWithNoPatch]).replay_workflow(history)

    play_following(scene)


# --- A course (the spec's "The workflow") --------------------------------------------


@pytest.mark.parametrize("ending", ["not_found", "closed", "no_notice"])
def test_a_course_looks_and_waits_until_a_look_says_nothing_is_left(
    server: str, ending: str
) -> None:
    """protects=a course is a look, a wait of the look's own seconds and
    the look again, and it ends, with the code as its result, where a
    look gives one of the three codes that end it (the spec's "The
    workflow");
    fails_when=a look is not the activity `look_at_violation` under the
    id `look`, with five minutes to end and one attempt, on the
    company's queue; the look's function is not handed the worker's
    company, the id as the course was handed it and the worker's day of
    UTC; a wait is not a timer of the seconds the look returned; a code
    that waits ends the course or one of the three does not; a look is
    made after the one that ended it; or the course's result is not that
    code;
    no_claim=the look's function is the test's own; the seconds are
    those of `--look-every`, one.
    """

    async def scene() -> None:
        violation = uuid4()
        found = following(looks=Looks({str(violation): ["before_day", "later_round"]}))
        client = await Client.connect(server)
        await found.follower.begin(client)
        await started_by_the_test(client, found, violation, LOOK_TIMEOUT, LOST_WAIT)
        await looked(found, violation, 2)
        assert await runs(client, violation)
        found.looks.codes[str(violation)] = [ending]
        assert await ended_with(client, violation) == ending

        made = found.looks.at(violation)
        assert made >= 3
        assert found.looks.calls == [(str(violation), NOON.date())] * made
        assert set(found.looks.companies) == {found.company_id}
        history = await history_of(client, violation)
        assert steps_of(history) == [*["look", "wait 1s"] * (made - 1), "look"]
        scheduled = events_of(history, "ACTIVITY_TASK_SCHEDULED")
        assert {step["activityType"]["name"] for step in scheduled} == {
            "look_at_violation"
        }
        assert {step["taskQueue"]["name"] for step in scheduled} == {
            f"work-{found.company_id}-violations"
        }
        assert {step["startToCloseTimeout"] for step in scheduled} == {"300s"}
        assert {step["retryPolicy"]["maximumAttempts"] for step in scheduled} == {1}
        assert all(
            "heartbeatTimeout" not in step or step["heartbeatTimeout"] == "0s"
            for step in scheduled
        )
        assert {tuple(payloads_of(step["input"])) for step in scheduled} == {
            (str(violation),)
        }
        (ended,) = events_of(history, "WORKFLOW_EXECUTION_COMPLETED")
        assert payloads_of(ended) == [ending]
        # What the worker printed: each code once, as it became another.
        assert found.lines == [
            f"work: violation {violation}: before_day",
            f"work: violation {violation}: later_round",
            f"work: violation {violation}: {ending}",
        ]

    play_following(scene)


def test_a_look_that_is_lost_is_made_again_after_the_wait_for_a_lost_look(
    server: str,
) -> None:
    """protects=a look that is lost is made again by its course's own
    loop, after the wait the course was handed for it, and nothing of
    what the function raised or returned reaches Temporal (criterion 9;
    worker rules 7 and 8);
    fails_when=a look whose function raises, or returns what is no look,
    fails its activity, is tried a second time by the server, ends the
    course, or is followed by a wait of the look's own second and not of
    the wait after a lost look; the worker's output does not hold the
    error's class and text, or holds what a function returned that is no
    code; or the history holds the made-up name the error's text and the
    returned text hold;
    no_claim=the look's function is the test's own; the wait after a lost
    look is two seconds here, handed to the course by the test.
    """

    async def scene() -> None:
        violation = uuid4()
        found = following(
            looks=Looks(
                {
                    str(violation): [
                        RuntimeError(f"the reading of {A_NAME} failed"),
                        f"a text that is no code, of {A_NAME}",
                        Look("no code of a look"),
                        ["closed", 1],
                        SystemExit(f"{A_NAME} asked to leave"),
                        "closed",
                    ]
                }
            )
        )
        client = await Client.connect(server)
        await found.follower.begin(client)
        await started_by_the_test(client, found, violation, LOOK_TIMEOUT, 2)
        assert await ended_with(client, violation, 2 * LIMIT) == "closed"

        history = await history_of(client, violation)
        assert steps_of(history) == [*["look", "wait 2s"] * 5, "look"]
        assert "ACTIVITY_TASK_FAILED" not in kinds_of(history)
        assert "ACTIVITY_TASK_TIMED_OUT" not in kinds_of(history)
        assert "WORKFLOW_TASK_FAILED" not in kinds_of(history)
        results = [
            payloads_of(done)[0]
            for done in events_of(history, "ACTIVITY_TASK_COMPLETED")
        ]
        assert results == [*[["lost", 1]] * 5, ["closed", 1]]
        assert {
            step["retryPolicy"]["maximumAttempts"]
            for step in events_of(history, "ACTIVITY_TASK_SCHEDULED")
        } == {1}
        # The whole history as text, each payload as what its bytes
        # decode to. The needles are the name, its parts and a sentence:
        # none can stand in a time, a number or an id (see `A_NAME`).
        whole = "\n".join(texts_of(history))
        assert A_NAME not in whole and "no code of a look" not in whole
        for part in A_NAME.replace("-", " ").split():
            assert part not in whole
        # The search sees what it looks for: the course's own id.
        assert str(violation) in whole and "lost" in whole
        assert found.lines == [
            (
                f"work: violation {violation}: lost: RuntimeError: the reading of "
                f"{A_NAME} failed"
            ),
            f"work: violation {violation}: lost: the step returned no code",
            f"work: violation {violation}: lost: the step returned no code",
            f"work: violation {violation}: lost: the step returned no code",
            f"work: violation {violation}: lost: SystemExit: {A_NAME} asked to leave",
            f"work: violation {violation}: closed",
        ]

    play_following(scene)


# serial: a course is handed one second for every look here, the looks that are
# meant to succeed among them, and a look made beside other tests can take longer
@pytest.mark.serial
def test_a_look_that_times_out_is_lost_and_tried_once(server: str) -> None:
    """protects=a look whose activity fails all the same, by its timeout,
    which the server says and no function of the product, is `lost`: the
    course goes on and makes the look again after the wait for a lost
    look (the spec's "The workflow"; worker rule 8);
    fails_when=a look that takes longer than the timeout the course was
    handed fails the course or its task, is tried a second time under the
    same schedule, or is followed by another wait than the one for a lost
    look;
    no_claim=the timeout is one second here and the wait two, handed to
    the course by the test; the held look is let go once the server has
    said that it timed out, and what it then returns goes nowhere.
    """

    async def scene() -> None:
        violation = uuid4()
        looks = Looks({str(violation): ["before_day", "closed"]})
        release = threading.Event()
        looks.held[str(violation)] = release
        found = following(looks=looks)
        client = await Client.connect(server)
        await found.follower.begin(client)
        await started_by_the_test(client, found, violation, 1, 2)

        async def timed_out() -> bool:
            return "ACTIVITY_TASK_TIMED_OUT" in kinds_of(
                await history_of(client, violation)
            )

        await until(timed_out, "the server to say that the look timed out")
        release.set()
        assert await ended_with(client, violation) == "closed"
        history = await history_of(client, violation)
        assert steps_of(history) == ["look", "wait 2s", "look"]
        assert kinds_of(history).count("ACTIVITY_TASK_TIMED_OUT") == 1
        assert kinds_of(history).count("ACTIVITY_TASK_STARTED") == 2
        assert {
            step["startToCloseTimeout"]
            for step in events_of(history, "ACTIVITY_TASK_SCHEDULED")
        } == {"1s"}
        assert "WORKFLOW_TASK_FAILED" not in kinds_of(history)

    play_following(scene)


def test_a_course_handed_what_it_does_not_take_reads_each_as_its_default(
    server: str,
) -> None:
    """protects=a course that Temporal's UI, or anything else, starts
    with values of any kind fails no task: a timeout and a wait that are
    not in range are read as five minutes and an hour, and whatever
    stands in the id's place is handed on as it came and looked at
    (the spec's "The workflow"; worker rule 9);
    fails_when=a course started with a text for its timeout and a
    negative number for its wait, or with a list in its id's place,
    fails a workflow task, gives its look another timeout than 300
    seconds, waits another time than 3,600 seconds after a lost look, or
    does not hand the look what it was handed;
    no_claim=the hour is read in the history as the timer's length and
    is not waited for: the test ends that course.
    """

    async def scene() -> None:
        violation = uuid4()
        found = following(
            looks=Looks({str(violation): [ValueError("lost on purpose")]}),
            look_every=None,
        )
        client = await Client.connect(server)
        await found.follower.begin(client)
        await started_by_the_test(client, found, violation, "soon", -5)

        async def waits() -> bool:
            return "TIMER_STARTED" in kinds_of(await history_of(client, violation))

        await until(waits, "the course to wait after its lost look")
        history = await history_of(client, violation)
        assert steps_of(history) == ["look", "wait 3600s"]
        (scheduled,) = events_of(history, "ACTIVITY_TASK_SCHEDULED")
        assert scheduled["startToCloseTimeout"] == "300s"
        assert "WORKFLOW_TASK_FAILED" not in kinds_of(history)
        await end_course(client, violation)

        # Anything in the id's place: it is handed on, looked at, and the
        # worker prints no character of it.
        odd = ["not", "an", "id"]
        found.looks.codes[repr(odd)] = ["not_found"]
        handle = await client.start_workflow(
            WORKFLOW, args=[odd], id=f"violation-odd-{uuid4()}", task_queue=found.queue
        )
        assert await asyncio.wait_for(handle.result(), LIMIT) == "not_found"
        assert found.looks.calls[-1][0] == odd
        assert found.lines[-1] == "work: violation ?: not_found"

    play_following(scene)


def test_an_id_is_printed_only_where_it_is_the_text_of_an_id() -> None:
    """protects=nothing Temporal hands a worker reaches its output but
    the text of an id: whatever else stands in a course's first place is
    printed as `?` (the spec's "The worker");
    fails_when=`printed_id` gives anything but `?` for a value that is
    no text, for a text that is no id, or for an id written another way
    than the database writes one, or does not give the text of an id as
    it came;
    no_claim=the function alone.
    """
    one = uuid4()
    assert printed_id(str(one)) == str(one)
    for odd in (
        one,
        None,
        7,
        ["a"],
        "",
        "a line\nwork: stopped after 9 passes",
        str(one).upper() if str(one).upper() != str(one) else "A" + str(one)[1:],
        str(one).replace("-", ""),
        "{" + str(one) + "}",
        "urn:uuid:" + str(one),
        " " + str(one),
    ):
        assert printed_id(odd) == "?", odd


# --- The proposing, behind its patch (criterion 10) ----------------------------------


def test_a_look_that_says_seen_again_is_followed_by_the_proposing(server: str) -> None:
    """protects=where a look gives `seen_again`, a course started under
    the code as it is executes the proposing before it waits, once for
    that look, and the proposing's result decides nothing: whatever it
    gave, the course waits the look's own seconds and looks again (the
    spec's "The workflow"; criterion 10's last clause);
    fails_when=a look `seen_again` is not followed by the activity
    `propose_violation_notice` under the id `propose`, with the id as
    the course was handed it, five minutes to end and one attempt; the
    proposing is executed after a look of another code, or twice for one
    look; a proposing that gave `stopped`, raised, or returned what is no
    code ends the course, fails a task, or changes the wait; the history
    holds another marker than the one of the patch `proposes-a-notice`,
    or more than one; or what the proposing raised reaches the history;
    no_claim=the look's and the proposing's functions are the test's
    own; the product's own are run by the tests that commit.
    """

    async def scene() -> None:
        violation = uuid4()
        looks = Looks(
            {
                str(violation): [
                    "before_day",
                    "seen_again",
                    "seen_again",
                    "notice_waits",
                    "seen_again",
                    "seen_again",
                    "closed",
                ]
            }
        )
        proposes = Proposes(
            [
                Proposing("stopped", "notice not proposed: no_rule"),
                RuntimeError(f"the letter of {A_NAME} could not be drafted"),
                f"a text that is no code, of {A_NAME}",
                Proposing("proposed", f"notice 2 proposed for {A_NAME}"),
            ]
        )
        found = following(violations=[violation], looks=looks, proposes=proposes)
        client = await Client.connect(server)
        await found.follower.begin(client)
        assert await ended_with(client, violation, 2 * LIMIT) == "closed"

        history = await history_of(client, violation)
        assert steps_of(history) == [
            *["look", "wait 1s"],
            *["look", "propose", "wait 1s"] * 2,
            *["look", "wait 1s"],
            *["look", "propose", "wait 1s"] * 2,
            "look",
        ]
        assert results_of(history) == [
            ["before_day", 1],
            ["seen_again", 1],
            "stopped",
            ["seen_again", 1],
            "lost",
            ["notice_waits", 1],
            ["seen_again", 1],
            "lost",
            ["seen_again", 1],
            "proposed",
            ["closed", 1],
        ]
        proposings = [
            step
            for step in events_of(history, "ACTIVITY_TASK_SCHEDULED")
            if step["activityId"] == "propose"
        ]
        assert len(proposings) == 4
        for step in proposings:
            assert step["activityType"]["name"] == "propose_violation_notice"
            assert payloads_of(step["input"]) == [str(violation)]
            assert step["startToCloseTimeout"] == "300s"
            assert step["retryPolicy"]["maximumAttempts"] == 1
            assert step["taskQueue"]["name"] == found.queue
        assert proposes.calls == [(str(violation), NOON.date())] * 4
        # One marker, written at the first `seen_again`, with the patch's
        # id; and the search attribute the SDK writes for a patch.
        assert patches_of(history) == [{"id": "proposes-a-notice", "deprecated": False}]
        assert change_versions_of(history) == [
            {"TemporalChangeVersion": ["proposes-a-notice"]}
        ]
        for kind in ("ACTIVITY_TASK_FAILED", "WORKFLOW_TASK_FAILED"):
            assert kind not in kinds_of(history)
        # The whole history as text, each payload as what its bytes
        # decode to. The needles are the three parts of the name: none
        # can stand in a time, a number or an id (see `A_NAME`).
        whole = "\n".join(texts_of(history))
        for part in A_NAME.replace("-", " ").split():
            assert part not in whole
        assert str(violation) in whole and "seen_again" in whole
        # What the proposing said went to the worker's output alone. The
        # lines are chosen by `notice` after the violation's id and by
        # `lost`: words with letters after `f`, which the id in a line,
        # the one thing in it that changes from run to run, cannot hold.
        of_the_proposing = [
            line
            for line in found.lines
            if "notice" in line.split(": ", 2)[-1] or "lost" in line
        ]
        assert of_the_proposing == [
            f"work: violation {violation}: notice not proposed: no_rule",
            (
                f"work: violation {violation}: lost: RuntimeError: the letter of "
                f"{A_NAME} could not be drafted"
            ),
            f"work: violation {violation}: notice_waits",
            f"work: violation {violation}: lost: the step returned no code",
            f"work: violation {violation}: notice 2 proposed for {A_NAME}",
        ]

    play_following(scene)


async def passed_a_wait_after(client: Client, violation: object, code: str) -> None:
    """Wait, with the limit, until a course's history holds a look of a
    code and, after it, the start of a wait: the course has passed the
    place of the change under the code that carried it."""

    async def passed() -> bool:
        if not await runs(client, violation):
            return False
        history = await history_of(client, violation)
        kinds = kinds_of(history)
        if "ACTIVITY_TASK_COMPLETED" not in kinds:
            return False
        results = results_of(history)
        return (
            bool(results)
            and results[0] == [code, 1]
            and "TIMER_STARTED" in kinds[kinds.index("ACTIVITY_TASK_COMPLETED") :]
        )

    await until(passed, f"a look {code} and the wait after it in the history")


def test_a_course_that_met_seen_again_under_the_first_stage_keeps_its_steps(
    server: str,
) -> None:
    """protects=a change to a running workflow, made behind a patch,
    fails no course that runs: a course that a worker of the first
    stage's code started, that made a look `seen_again` there and whose
    wait after it is in its history, is carried on by a worker of the
    code as it is, and keeps the first stage's steps to its end
    (criterion 10; the spec's known limit on such a run);
    fails_when=the course fails a workflow task under the later worker,
    or stops; a later look `seen_again` of it is followed by a
    proposing; its history gains a marker of the patch; the later worker
    makes no look of it; or it does not complete with `closed` once a
    look gives that;
    no_claim=the two workers are two followers in one process, one after
    the other, the first with the first stage's workflow in the place of
    the real one and both with the same scripted functions; no course
    of the first stage exists outside the tests.
    """

    async def scene() -> None:
        company, violation = uuid4(), uuid4()
        before = following(
            company_id=company,
            violations=[violation],
            looks=Looks({str(violation): ["seen_again"]}),
            first_stage=True,
        )
        client = await Client.connect(server)
        await before.follower.begin(client)
        await passed_a_wait_after(client, violation, "seen_again")
        await before.follower.end()
        assert before.proposes.calls == []
        assert await runs(client, violation)
        looks_before = before.looks.at(violation)
        assert looks_before >= 1

        after = following(
            company_id=company,
            violations=[violation],
            looks=Looks(
                {str(violation): ["seen_again", "seen_again", "seen_again", "closed"]}
            ),
        )
        await after.follower.begin(await Client.connect(server))
        assert await ended_with(client, violation, 2 * LIMIT) == "closed"

        assert after.looks.at(violation) == 4
        assert after.proposes.calls == [] and before.proposes.calls == []
        history = await history_of(client, violation)
        made = looks_before + 4
        assert steps_of(history) == [*["look", "wait 1s"] * (made - 1), "look"]
        assert results_of(history) == [*[["seen_again", 1]] * (made - 1), ["closed", 1]]
        assert patches_of(history) == [] and change_versions_of(history) == []
        for kind in (
            "WORKFLOW_TASK_FAILED",
            "WORKFLOW_TASK_TIMED_OUT",
            "ACTIVITY_TASK_FAILED",
        ):
            assert kind not in kinds_of(history)
        # One run from its start under the first stage to its end.
        assert len(await runs_of(client, violation)) == 1

    play_following(scene)


@pytest.mark.parametrize("began_under", ["the first stage", "the code as it is"])
def test_a_course_that_met_no_seen_again_before_proposes_at_its_first(
    server: str, began_under: str
) -> None:
    """protects=every run but one that passed the patch's place under
    the code before proposes: a course that the first stage's worker
    started and whose looks there gave another code proposes at its
    first `seen_again` under the code as it is, and so does a course
    started under that code (criterion 10);
    fails_when=a course whose looks under the first stage gave
    `before_day`, carried on by a worker of the code as it is, or a
    course that worker started itself, does not execute the proposing
    after its first look `seen_again`, executes it more than once for
    that look, writes no marker of the patch or more than one, fails a
    workflow task, or does not complete with `closed`;
    no_claim=two followers in one process, one after the other, with
    scripted functions; in the second case the first is not run at all.
    """

    async def scene() -> None:
        company, violation = uuid4(), uuid4()
        client = await Client.connect(server)
        looks_before = 0
        if began_under == "the first stage":
            before = following(
                company_id=company,
                violations=[violation],
                looks=Looks({str(violation): ["before_day"]}),
                first_stage=True,
            )
            await before.follower.begin(client)
            await passed_a_wait_after(client, violation, "before_day")
            await before.follower.end()
            looks_before = before.looks.at(violation)
            assert before.proposes.calls == [] and looks_before >= 1

        after = following(
            company_id=company,
            violations=[violation],
            looks=Looks({str(violation): ["seen_again", "notice_waits", "closed"]}),
        )
        await after.follower.begin(await Client.connect(server))
        assert await ended_with(client, violation, 2 * LIMIT) == "closed"

        assert after.proposes.calls == [(str(violation), NOON.date())]
        history = await history_of(client, violation)
        assert steps_of(history) == [
            *["look", "wait 1s"] * looks_before,
            *["look", "propose", "wait 1s"],
            *["look", "wait 1s"],
            "look",
        ]
        assert patches_of(history) == [{"id": "proposes-a-notice", "deprecated": False}]
        assert change_versions_of(history) == [
            {"TemporalChangeVersion": ["proposes-a-notice"]}
        ]
        for kind in ("WORKFLOW_TASK_FAILED", "WORKFLOW_TASK_TIMED_OUT"):
            assert kind not in kinds_of(history)
        assert len(await runs_of(client, violation)) == 1

    play_following(scene)


# --- The two activities, called as the plain functions they are ----------------------


@dataclass
class Bench:
    """One worker's two activities with a clock, an output and functions
    of the test's own: what the look and the proposing were called with,
    what they give, and what the worker printed."""

    company: UUID = field(default_factory=uuid4)
    now: datetime.datetime = NOON
    look_every: int | None = None
    lines: list[str] = field(default_factory=list)
    order: list[str] = field(default_factory=list)
    looks: list[tuple[UUID, Any, datetime.date]] = field(default_factory=list)
    proposals: list[tuple[UUID, Any, datetime.date]] = field(default_factory=list)
    look_gives: Any = None
    propose_gives: Any = None
    output_fails: bool = False
    # What the next closings of the old connections raise, one each; a
    # None, and every closing after the list, raises nothing.
    closing_raises: list[BaseException | None] = field(default_factory=list)

    def __post_init__(self) -> None:
        def write(line: str) -> None:
            if self.output_fails:
                raise OSError("the worker's output is gone")
            self.lines.append(line)

        def close() -> None:
            self.order.append("close connections")
            raised = self.closing_raises.pop(0) if self.closing_raises else None
            if raised is not None:
                raise raised

        def look(company: UUID, handed: object, today: datetime.date) -> Any:
            self.order.append("look")
            self.looks.append((company, handed, today))
            if isinstance(self.look_gives, BaseException):
                raise self.look_gives
            return self.look_gives

        def propose(company: UUID, handed: object, today: datetime.date) -> Any:
            self.order.append("propose")
            self.proposals.append((company, handed, today))
            if isinstance(self.propose_gives, BaseException):
                raise self.propose_gives
            return self.propose_gives

        work = Work(
            self.company,
            ("close",),
            stand_in=True,
            write=write,
            close_connections=close,
            utc_now=lambda: self.now,
        )
        said = Said()
        self.said = said
        self.look = look_activity(work, said, look, self.look_every)
        self.propose = propose_activity(work, said, propose, self.look_every)


def at(hour: int, minute: int = 0, second: int = 0) -> datetime.datetime:
    """A moment of the tests' day, 2026-06-10, in UTC."""
    return datetime.datetime(2026, 6, 10, hour, minute, second, tzinfo=datetime.UTC)


def test_a_look_is_handed_the_workers_company_and_day_and_returns_code_and_seconds() -> (
    None
):
    """protects=the day of a look is the worker's, of UTC, taken once
    for the look and for the wait after it, and what the activity
    returns is the look's code with the seconds to the next look moment
    (the spec's "The worker" and decision 6);
    fails_when=the activity does not close the old connections before
    the look, hands the look another company than its worker's, another
    value than it was handed, or another day than the day of UTC of the
    worker's clock, a moment before and a moment after midnight; returns
    anything but the list of the look's code and of the seconds from
    that moment to 15:00 UTC of the day after the notice's day, or to
    the next 15:00 UTC for another code; or, with `--look-every`,
    another number than that one;
    no_claim=the activity is called as the plain function it is, with no
    server; the seconds are written out here, worked out by hand.
    """
    violation = str(uuid4())
    bench = Bench(now=at(23, 59, 59))
    bench.look_gives = Look("before_day", datetime.date(2026, 6, 12))
    # From 23:59:59 on the 10th to 15:00 on the 13th: one second, two
    # days and fifteen hours.
    assert bench.look(violation) == ["before_day", 1 + 2 * 86_400 + 15 * 3_600]
    assert bench.looks == [(bench.company, violation, datetime.date(2026, 6, 10))]
    assert bench.order == ["close connections", "look", "close connections"]
    assert bench.lines == [f"work: violation {violation}: before_day"]

    # A second later the day of UTC is the next: the look is handed it.
    bench.now = datetime.datetime(2026, 6, 11, 0, 0, 0, tzinfo=datetime.UTC)
    bench.look_gives = Look("later_round")
    assert bench.look(violation) == ["later_round", 15 * 3_600]
    assert bench.looks[-1] == (bench.company, violation, datetime.date(2026, 6, 11))

    # A moment in another zone is the same moment: its day of UTC.
    bench.now = datetime.datetime(
        2026, 6, 10, 20, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=-8))
    )
    assert bench.look(violation) == ["later_round", 11 * 3_600]
    assert bench.looks[-1][2] == datetime.date(2026, 6, 11)

    # A code that ends a course: one second, which nothing waits.
    bench.look_gives = Look("closed")
    assert bench.look(violation) == ["closed", 1]

    # With `--look-every` every wait is that number.
    quick = Bench(now=at(3), look_every=5)
    quick.look_gives = Look("before_day", datetime.date(2030, 1, 1))
    assert quick.look(violation) == ["before_day", 5]
    quick.look_gives = Look("seen_again")
    assert quick.look(violation) == ["seen_again", 5]


@pytest.mark.parametrize(
    "returned",
    [
        None,
        "seen_again",
        ["seen_again", 5],
        Look("no code of a look"),
        Look("lost"),
        Look("proposed"),
        Look(""),
    ],
)
def test_a_look_that_returns_no_look_is_lost_and_nothing_of_it_is_printed(
    returned: Any,
) -> None:
    """protects=nothing but a code of the ten and a number leaves the
    look's activity, whatever its function returned: worker rule 7 rests
    on the activity's own check and not on what `look` returns today;
    fails_when=a value that is no look, or a look whose code is none of
    the ten, a code of the proposing or `lost` among them, is handed on,
    is printed, or raises;
    no_claim=the activity is called as the plain function it is; that
    the history then holds `lost` alone is the test with a server.
    """
    violation = str(uuid4())
    bench = Bench()
    bench.look_gives = returned
    assert bench.look(violation) == ["lost", 1]
    assert bench.lines == [
        f"work: violation {violation}: lost: the step returned no code"
    ]


def test_an_activity_raises_nothing_whatever_fails() -> None:
    """protects=an activity raises nothing: an exception that left it
    would be written into the course's history with its text and its
    traceback (worker rule 7);
    fails_when=a look or a proposing whose function raises, a
    `SystemExit` and a `KeyboardInterrupt` among it, or whose worker's
    output fails, raises out of the activity, or returns anything but
    `lost`, with 1 beside it for the look; or the line of what was lost
    does not hold the error's class and text;
    no_claim=the activities are called as the plain functions they are;
    the output that fails is the test's own.
    """
    violation = str(uuid4())
    for raised in (
        RuntimeError("no row"),
        SystemExit("asked to leave"),
        KeyboardInterrupt(),
    ):
        bench = Bench()
        bench.look_gives = raised
        bench.propose_gives = raised
        assert bench.look(violation) == ["lost", 1]
        assert bench.propose(violation) == "lost"
        said = f"{type(raised).__name__}: {raised}"
        assert bench.lines == [f"work: violation {violation}: lost: {said}"] * 2

    # An output that fails: nothing is raised, and nothing is printed.
    silent = Bench(output_fails=True)
    silent.look_gives = Look("seen_again")
    silent.propose_gives = Proposing("proposed", "notice 2 proposed")
    assert silent.look(violation) == ["lost", 1]
    assert silent.propose(violation) == "lost"
    silent.look_gives = ValueError("no look")
    assert silent.look(violation) == ["lost", 1]
    assert silent.lines == []

    # What was handed is printed only where it is the text of an id.
    odd = Bench()
    odd.look_gives = Look("not_found")
    assert odd.look({"a line": "work: stopped after 9 passes"}) == ["not_found", 1]
    assert odd.lines == ["work: violation ?: not_found"]


def test_a_notice_is_proposed_only_in_the_hours_its_day_is_the_day() -> None:
    """protects=a notice carries the day it was proposed, so none is
    proposed outside the hours 10:00 to 24:00 UTC, when the day of UTC
    is tomorrow or yesterday somewhere in the fifty states; with
    `--look-every`, for a demonstration, one is proposed at any hour
    (the spec's decision 6 and "The worker");
    fails_when=at 09:59:59 UTC the activity calls the proposing, returns
    another code than `not_now`, or does not print that code once and
    then nothing while it stands; at 10:00:00 and at 23:59:59 it does
    not call the proposing with its worker's company, what it was
    handed and the day of UTC; or, with `--look-every`, it gives
    `not_now` at an early hour;
    no_claim=the activity is called as the plain function it is; the
    hours' rule itself, `may_propose`, is held at its edges by the tests
    of `agents/follow.py`.
    """
    violation = str(uuid4())
    bench = Bench(now=at(9, 59, 59))
    bench.propose_gives = Proposing("proposed", "notice 2 proposed")
    assert bench.propose(violation) == "not_now"
    assert bench.propose(violation) == "not_now"
    assert bench.proposals == []
    # Before each of the two calls and again as each returns.
    assert bench.order == ["close connections"] * 4
    assert bench.lines == [f"work: violation {violation}: not_now"]

    bench.now = at(10)
    assert bench.propose(violation) == "proposed"
    bench.now = at(23, 59, 59)
    assert bench.propose(violation) == "proposed"
    day = datetime.date(2026, 6, 10)
    assert bench.proposals == [(bench.company, violation, day)] * 2
    assert bench.lines == [
        f"work: violation {violation}: not_now",
        f"work: violation {violation}: notice 2 proposed",
    ]

    quick = Bench(now=at(3), look_every=5)
    quick.propose_gives = Proposing("proposed", "notice 2 proposed")
    assert quick.propose(violation) == "proposed"
    assert quick.proposals == [(quick.company, violation, day)]


def test_a_look_whose_wait_is_the_longest_is_a_look_and_not_lost() -> None:
    """protects=the longest wait is a wait: a look whose seconds are
    exactly the longest, which is every `before_day` whose look moment
    is a week or more off, leaves the activity as that look with 604,800
    beside it, and is not lost (the round of repairs of S3, B2; the
    spec's "The workflow");
    fails_when=the look's activity takes a number of seconds equal to
    the longest wait for no number of a look: it returns `lost`, or
    prints the line of a lost look, for a `before_day` whose day is
    eight days off, twenty days off or years off, or whose look moment
    is seven days off to the second; or it returns another number than
    604,799 for a look moment one second nearer;
    no_claim=the activity is called as the plain function it is; the cut
    itself is `seconds_to_wait`'s, held by its own tests, and that a
    course then waits 604,800 seconds is the workflow's own check, held
    by the test of what it reads.
    """
    violation = str(uuid4())
    assert follow.LONGEST_WAIT == violation_course.LONGEST_WAIT == 604_800
    bench = Bench(now=at(12))
    # From noon on the 10th the look moment after each of these days is
    # more than seven days off: the wait is cut to the longest.
    for cure_by in (
        datetime.date(2026, 6, 18),
        datetime.date(2026, 6, 30),
        datetime.date(2030, 1, 1),
    ):
        bench.look_gives = Look("before_day", cure_by)
        assert bench.look(violation) == ["before_day", 604_800], cure_by
    assert bench.lines == [f"work: violation {violation}: before_day"]

    # From 15:00 on the 10th to 15:00 on the 17th, the day after the
    # 16th: seven days to the second, with nothing cut.
    exact = Bench(now=at(15))
    exact.look_gives = Look("before_day", datetime.date(2026, 6, 16))
    assert exact.look(violation) == ["before_day", 604_800]
    exact.now = at(15, 0, 1)
    assert exact.look(violation) == ["before_day", 604_799]
    assert exact.lines == [f"work: violation {violation}: before_day"]


def test_a_proposing_is_handed_the_day_of_utc_of_a_moment_of_another_zone() -> None:
    """protects=the proposing's day is the worker's day of UTC, as the
    look's is: a notice carries that day, whatever zone the worker's
    clock gives its moment in (the round of repairs of S3, B8; the
    spec's decision 6);
    fails_when=for a moment given in another zone the activity hands the
    proposing the day of that zone and not the day of UTC of the same
    moment: east of UTC, where the zone's day is the next, and west of
    it, where it is the day before;
    no_claim=the activity is called as the plain function it is. The
    first moment is within the hours in which a notice is proposed, and
    the second is proposed at with `--look-every`.
    """
    violation = str(uuid4())
    # 01:00 on the 11th, nine hours east of UTC, is 16:00 UTC on the 10th.
    east = Bench(
        now=datetime.datetime(
            2026, 6, 11, 1, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=9))
        )
    )
    east.propose_gives = Proposing("proposed", "notice 2 proposed")
    assert east.propose(violation) == "proposed"
    assert east.proposals == [(east.company, violation, datetime.date(2026, 6, 10))]

    # 20:00 on the 10th, eight hours west of UTC, is 04:00 UTC on the 11th.
    west = Bench(
        now=datetime.datetime(
            2026, 6, 10, 20, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=-8))
        ),
        look_every=5,
    )
    west.propose_gives = Proposing("proposed", "notice 2 proposed")
    assert west.propose(violation) == "proposed"
    assert west.proposals == [(west.company, violation, datetime.date(2026, 6, 11))]


def test_an_activity_closes_the_old_connections_again_as_it_returns() -> None:
    """protects=the one thread of the courses holds no session of the
    database from one look to the next: each activity closes the old
    connections before its function and again once the function has
    returned or raised, whatever came of it, and still returns nothing
    but its code (the round of repairs of S3, C2);
    fails_when=a look or a proposing does not close the old connections
    after its function, where the function returned its value, returned
    what is none, or raised, or where the hour kept the proposing from
    being called; a closing that raises after the function leaves the
    activity, a `SystemExit` among what it raises, changes the code the
    activity returns, or is not said on the worker's output with its
    class and its text; or a closing that raises before the function is
    anything but `lost`, or is followed by a call of the function;
    no_claim=the activities are called as the plain functions they are,
    and the closing is the test's own, which keeps its place in the
    order. That the real closing leaves the thread with no session is
    the test with the database, in the file beside this one.
    """
    violation = str(uuid4())
    around_a_look = ["close connections", "look", "close connections"]
    around_a_proposing = ["close connections", "propose", "close connections"]

    # A function that returns its value, and one that returns none.
    bench = Bench()
    bench.look_gives = Look("later_round")
    bench.propose_gives = Proposing("proposed", "notice 2 proposed")
    assert bench.look(violation) == ["later_round", 3 * 3_600]
    assert bench.order == around_a_look
    assert bench.propose(violation) == "proposed"
    assert bench.order == around_a_look + around_a_proposing
    bench.look_gives = None
    bench.propose_gives = None
    assert bench.look(violation) == ["lost", 1]
    assert bench.propose(violation) == "lost"
    assert bench.order == 2 * (around_a_look + around_a_proposing)

    # A function that raises.
    raising = Bench()
    raising.look_gives = RuntimeError("no row")
    raising.propose_gives = SystemExit("asked to leave")
    assert raising.look(violation) == ["lost", 1]
    assert raising.propose(violation) == "lost"
    assert raising.order == around_a_look + around_a_proposing

    # A closing that raises once the function has returned: the code
    # stands, nothing leaves the activity, and the worker says so.
    for raised in (
        OperationalError("the server closed the connection"),
        SystemExit("asked to leave"),
    ):
        said = f"its session was not closed: {type(raised).__name__}: {raised}"
        after = Bench()
        after.look_gives = Look("later_round")
        after.closing_raises = [None, raised]
        assert after.look(violation) == ["later_round", 3 * 3_600]
        assert after.order == around_a_look
        assert after.lines == [
            f"work: violation {violation}: later_round",
            f"work: violation {violation}: {said}",
        ]
        after = Bench()
        after.propose_gives = Proposing("proposed", "notice 2 proposed")
        after.closing_raises = [None, raised]
        assert after.propose(violation) == "proposed"
        assert after.order == around_a_proposing
        assert after.lines == [
            f"work: violation {violation}: notice 2 proposed",
            f"work: violation {violation}: {said}",
        ]

    # A closing that raises before the function: lost, the function is
    # not called, and the old connections are closed again all the same.
    before = Bench()
    before.look_gives = Look("later_round")
    before.closing_raises = [OperationalError("no server")]
    assert before.look(violation) == ["lost", 1]
    assert before.order == ["close connections"] * 2
    assert before.looks == []
    assert before.lines == [
        f"work: violation {violation}: lost: OperationalError: no server"
    ]


def test_what_a_proposing_says_is_printed_once_until_it_is_another() -> None:
    """protects=a worker that looks every day at a violation it cannot
    propose a notice for says why once, and not every day; and a line of
    a proposed notice is printed as it came (the spec's "The worker");
    fails_when=the line a proposing gave is not printed, or is printed
    again while it is the last this process printed of that violation's
    proposing; `level_off` or `no_agent`, which give no line, are not
    printed by their code, or are printed at every call; a code that
    gives no line and is none of those is printed; one violation's last
    is held against another's; or the activity returns another code
    than the proposing's;
    no_claim=the activity is called as the plain function it is, at
    noon of UTC; what is printed last is the process's own memory.
    """
    one, two = str(uuid4()), str(uuid4())
    bench = Bench()
    script: list[tuple[str, Proposing, list[str]]] = [
        (one, Proposing("level_off"), [f"work: violation {one}: level_off"]),
        (one, Proposing("level_off"), []),
        (two, Proposing("level_off"), [f"work: violation {two}: level_off"]),
        (one, Proposing("no_agent"), [f"work: violation {one}: no_agent"]),
        (one, Proposing("level_off"), [f"work: violation {one}: level_off"]),
        (
            one,
            Proposing("stopped", "notice not proposed: no_rule"),
            [f"work: violation {one}: notice not proposed: no_rule"],
        ),
        (one, Proposing("stopped", "notice not proposed: no_rule"), []),
        (
            one,
            Proposing("proposed", "notice 2 proposed for 2026-06-10"),
            [f"work: violation {one}: notice 2 proposed for 2026-06-10"],
        ),
        # A code of a look asked again under the lock, and a replay: no
        # line, and nothing printed.
        (one, Proposing("notice_waits"), []),
        (one, Proposing("closing_waits"), []),
        (one, Proposing("proposed_before"), []),
        (one, Proposing("not_found"), []),
    ]
    for handed, gives, printed in script:
        before = len(bench.lines)
        bench.propose_gives = gives
        assert bench.propose(handed) == gives.code
        assert bench.lines[before:] == printed, gives

    # What is no proposing is lost, and nothing of it is printed.
    no_text: Any = 7
    no_proposing: list[Any] = [
        None,
        "proposed",
        Proposing("seen_again"),
        Proposing("lost"),
        Proposing("not_now"),
        Proposing("stopped", no_text),
    ]
    for returned in no_proposing:
        fresh = Bench()
        fresh.propose_gives = returned
        assert fresh.propose(one) == "lost", returned
        assert fresh.lines == [
            f"work: violation {one}: lost: the step returned no code"
        ]


# --- A worker that follows (criterion 11) --------------------------------------------


async def runs_of(client: Client, violation: object) -> list[tuple[str, Any]]:
    """Every run of a violation's course the server's list names: its
    run id and its status, the earliest first."""
    found = [
        (execution.run_id, execution.status, execution.start_time)
        async for execution in client.list_workflows(
            f"WorkflowId = '{course_id_of(violation)}'"
        )
    ]
    return [(run_id, status) for run_id, status, _ in sorted(found, key=lambda x: x[2])]


def test_a_follower_starts_a_course_for_each_violation_to_follow(server: str) -> None:
    """protects=a worker that follows starts one course for each
    violation the product's tables give, under the violation's id, on
    the company's queue, handed the id and the two numbers and nothing
    else; a notice made while it runs has its course after the next
    round; and a course that is lost is started again from the tables
    (criterion 11; the spec's decisions 1 and 2);
    fails_when=a violation to follow has no running course, or one that
    is not to follow has one; a course's id is not `violation-<id>`, its
    type not `ViolationCourse`, its queue not `work-<company
    id>-violations`, its arguments not the id as a text, 300 and 3,600,
    or it is started with a memo, a search attribute, a header or a
    timeout of the execution; a round starts a second run where one
    runs; the worker does not print `work: violations: following 3`
    once, or prints it again while the number stands; a fourth
    violation has no course after the next round; or a course the test
    terminated is not started again;
    no_claim=the reading of the violations is the test's own, which
    gives three and leaves a closed one out, as the real one does by the
    test of `to_follow`; the looks are scripted.
    """

    async def scene() -> None:
        three = [uuid4() for _ in range(3)]
        closed = uuid4()
        found = following(violations=three)
        client = await Client.connect(server)
        await found.follower.begin(client)

        async def all_run() -> bool:
            return all([await runs(client, one) for one in three])

        await until(all_run, "a course for each of the three")

        async def read_again() -> bool:
            return len(found.readings) >= 4

        await until(read_again, "three more rounds of starting")
        assert set(found.readings) == {found.company_id}
        assert await status_of(client, closed) is None
        for one in three:
            # One run, whatever the rounds since.
            assert [status for _, status in await runs_of(client, one)] == [
                WorkflowExecutionStatus.RUNNING
            ]
            history = await history_of(client, one)
            began = history["events"][0]["workflowExecutionStartedEventAttributes"]
            assert began["workflowType"]["name"] == "ViolationCourse"
            assert began["taskQueue"]["name"] == f"work-{found.company_id}-violations"
            assert began["workflowId"] == f"violation-{one}"
            assert payloads_of(began["input"]) == [str(one), 300, 3_600]
            assert not began.get("memo") and not began.get("searchAttributes")
            assert not began.get("header")
            assert began.get("workflowExecutionTimeout", "0s") == "0s"
            assert began.get("workflowRunTimeout", "0s") == "0s"
            assert "cronSchedule" not in began
        # The lines of the following are chosen by how they begin, here
        # and in the tests below: words of the worker's own, before
        # anything in a line that changes from run to run.
        following_lines = [
            line for line in found.lines if line.startswith("work: violations:")
        ]
        assert following_lines == ["work: violations: following 3"]

        # A fourth notice, made while the worker runs.
        fourth = uuid4()
        found.violations.append(fourth)

        async def the_fourth_runs() -> bool:
            return await runs(client, fourth)

        await until(the_fourth_runs, "the fourth violation's course")

        # A course that is lost, by a person's hand in Temporal's UI.
        first_run = (await runs_of(client, three[0]))[0][0]
        await end_course(client, three[0])

        async def started_again() -> bool:
            listed = await runs_of(client, three[0])
            return len(listed) == 2 and listed[1][1] == WorkflowExecutionStatus.RUNNING

        await until(started_again, "the lost course to be started again")
        listed = await runs_of(client, three[0])
        assert listed[0] == (first_run, WorkflowExecutionStatus.TERMINATED)
        assert listed[1][0] != first_run
        assert [
            line for line in found.lines if line.startswith("work: violations:")
        ] == ["work: violations: following 3", "work: violations: following 4"]

        # One that is closed is no longer given, and the number is said.
        found.looks.codes[str(fourth)] = ["closed"]
        found.violations.remove(fourth)
        assert await ended_with(client, fourth) == "closed"

        async def said_three_again() -> bool:
            return found.lines.count("work: violations: following 3") == 2

        await until(said_three_again, "the number of the violations followed")
        assert [status for _, status in await runs_of(client, fourth)] == [
            WorkflowExecutionStatus.COMPLETED
        ]

    play_following(scene)


class FailsToStart(Client):
    """A client of the test's server whose next starts of a workflow
    raise what the test hands it, one each."""

    raises: list[BaseException]

    async def start_workflow(self, *arguments: Any, **options: Any) -> Any:
        if self.raises:
            raise self.raises.pop(0)
        return await super().start_workflow(*arguments, **options)


def test_a_round_that_fails_is_said_once_and_the_next_round_starts_what_it_missed(
    server: str,
) -> None:
    """protects=a round of starting that fails, at the database or at
    Temporal, ends no worker and loses no violation: it is said in one
    line that holds the error's class and nothing of its text, once
    until a round ends well, and the next round starts what was missed
    (criterion 11; the spec's "The worker");
    fails_when=a reading that raises, or a start that Temporal refuses,
    ends the follower's rounds, is said at every round, is said with the
    error's text, or is not said again after a round between them ended
    well; or a violation the failed rounds did not reach has no course
    after the first round that ends well;
    no_claim=the reading is the test's own and raises what the test
    hands it; the start that fails is a client of the test's that raises
    the SDK's own error.
    """

    async def scene() -> None:
        one, two = uuid4(), uuid4()
        found = following(violations=[one])
        found.reading_raises = [
            OperationalError(f"the database is away, said {A_NAME}"),
            OperationalError("still away"),
        ]
        real = await Client.connect(server)
        client = FailsToStart(real.service_client, namespace=real.namespace)
        client.raises = []
        await found.follower.begin(client)

        async def runs_now() -> bool:
            return await runs(real, one)

        await until(runs_now, "the course the failed rounds missed")
        assert len(found.readings) >= 3
        assert found.lines[:2] == [
            "work: violations: a round of starting failed: OperationalError",
            "work: violations: following 1",
        ]

        # Temporal refuses a start: the violation after it is not lost.
        found.violations.append(two)
        client.raises = [
            RPCError(f"{A_NAME} is away", RPCStatusCode.UNAVAILABLE, b""),
            RPCError("away again", RPCStatusCode.UNAVAILABLE, b""),
        ]

        async def the_second_runs() -> bool:
            return await runs(real, two)

        await until(the_second_runs, "the course the refused starts missed")
        assert not client.raises
        said = [line for line in found.lines if line.startswith("work: violations:")]
        assert said == [
            "work: violations: a round of starting failed: OperationalError",
            "work: violations: following 1",
            "work: violations: a round of starting failed: RPCError",
            "work: violations: following 2",
        ]
        # The worker's output as text. The needle is the name, which no
        # id of a violation or a company holds (see `A_NAME`).
        assert A_NAME not in "\n".join(found.lines)

    play_following(scene)


def test_a_second_worker_of_the_company_starts_none_anew_and_each_look_is_made_once(
    server: str,
) -> None:
    """protects=the company's queue is asked by every worker of the
    company, and two that run beside each other follow each violation
    once: a round of the second starts nothing where a course runs, and
    a look is carried out by one worker (criterion 11; the spec's
    decision 1);
    fails_when=a second follower of the company gives a violation a
    second run; the looks the two followers' functions were called for
    are more, or fewer, than the looks the courses' histories hold as
    completed; or a look's activity was started twice;
    no_claim=two followers in one process and one event loop, each with
    its own SDK worker, one thread and scripted functions: two
    processes are not shown.
    """

    async def scene() -> None:
        company = uuid4()
        three = [uuid4() for _ in range(3)]
        first = following(company_id=company, violations=three)
        second = following(company_id=company, violations=three)
        client = await Client.connect(server)
        await first.follower.begin(client)

        async def all_run() -> bool:
            return all([await runs(client, one) for one in three])

        await until(all_run, "a course for each of the three")
        # A connection of its own, as a second process has: the SDK
        # refuses two workers on one queue through one connection.
        await second.follower.begin(await Client.connect(server))

        async def each_looked_at() -> bool:
            return (
                all(first.looks.at(one) + second.looks.at(one) >= 4 for one in three)
                and len(second.readings) >= 3
            )

        await until(each_looked_at, "four looks at each violation and three rounds")
        await first.follower.end()
        await second.follower.end()
        for one in three:
            assert len(await runs_of(client, one)) == 1
            history = await history_of(client, one)
            made = first.looks.at(one) + second.looks.at(one)
            assert kinds_of(history).count("ACTIVITY_TASK_COMPLETED") == made
            assert kinds_of(history).count("ACTIVITY_TASK_STARTED") == made
        # Both said how many they follow, and the second started none.
        assert "work: violations: following 3" in first.lines
        assert "work: violations: following 3" in second.lines
        # Both carried looks out: the queue is the company's.
        assert first.looks.calls and second.looks.calls

    play_following(scene)


def test_a_look_is_printed_where_its_code_is_another_than_the_last(
    server: str,
) -> None:
    """protects=a worker that looks at a violation every day prints its
    code once and then nothing until the code is another, for each
    violation by itself (the spec's "The worker");
    fails_when=a code is printed at every look, a code that came back
    after another is not printed again, or one violation's code is held
    against another violation's last;
    no_claim=the looks are scripted; what is printed last is the
    process's own memory, and a worker that is started again prints each
    violation's code once more.
    """

    async def scene() -> None:
        one, two = uuid4(), uuid4()
        found = following(
            violations=[one, two],
            looks=Looks(
                {
                    str(one): ["before_day", "before_day", "later_round", "before_day"],
                    str(two): ["before_day"],
                }
            ),
        )
        client = await Client.connect(server)
        await found.follower.begin(client)
        await looked(found, one, 5)
        await looked(found, two, 3)
        await found.follower.end()
        # Each violation's lines are chosen by its whole id, thirty-six
        # characters drawn for it: the other's id, drawn apart, is not
        # that text, and a line holds no time and no other number.
        assert [line for line in found.lines if str(one) in line] == [
            f"work: violation {one}: before_day",
            f"work: violation {one}: later_round",
            f"work: violation {one}: before_day",
        ]
        assert [line for line in found.lines if str(two) in line] == [
            f"work: violation {two}: before_day"
        ]

    play_following(scene)


# --- The worker and its follower (criteria 12 and 13) --------------------------------


def with_a_follower(one: Any, **handed_in: Any) -> Following:
    """Give a worker of `started` a follower with scripted functions,
    for the worker's own company and with the worker's own output."""
    found = following(company_id=one.company_id, **handed_in)
    # The follower prints through the worker's own output, so that the
    # order of the two's lines is one.
    found.follower.work.write = one.carrier.work.write
    found.lines = one.lines
    one.carrier.follower = found.follower
    return found


# serial: waits one second and then holds that the worker has not ended, which a
# worker starved by other tests would pass as well
@pytest.mark.serial
def test_a_stop_leaves_the_courses_and_the_next_worker_carries_them_on(
    server: str,
) -> None:
    """protects=a worker that is told to stop ends well, finishes the
    look in hand, ends no course, and prints its last line last; and a
    worker of the company that is started after it makes the courses'
    next looks (criterion 12; worker rule 10 as this piece has it);
    fails_when=told to stop while a look is in hand, the worker's run
    raises, returns before that look has ended, makes a further look
    after it, prints a line after `work: stopped after 0 passes`, ends
    its schedule's absence wrongly, or leaves a course that is not
    running; or a second worker of the company does not carry the
    courses on, or starts a second run of one;
    no_claim=the steps of the passes and the looks are the tests' own,
    and the two workers run one after the other in one event loop.
    """

    async def scene() -> None:
        company = uuid4()
        two = [uuid4(), uuid4()]
        one = started(server, ("close",), interval=NEVER_DUE, company_id=company)
        found = with_a_follower(one, violations=two)
        running = one.run()
        client = await Client.connect(server)

        async def all_run() -> bool:
            return all([await runs(client, each) for each in two])

        await until(all_run, "a course for each of the two")
        await looked(found, two[0], 2)
        await looked(found, two[1], 2)

        # A look is held in hand, and the worker is told to stop. That
        # look gives another code than the last, so that it is printed
        # when it ends. What it gives is set only once it is held: a held
        # look reads what it gives after its release, and a look that
        # was begun before the holding gives what the looks gave before,
        # which prints no line.
        release = threading.Event()
        found.looks.held[str(two[0])] = release

        async def in_hand() -> bool:
            return str(two[0]) in found.looks.holding

        await until(in_hand, "a look to be in hand")
        found.looks.codes[str(two[0])] = ["later_round"]
        one.stop.set()
        done, _ = await asyncio.wait({running}, timeout=1)
        assert not done, "the worker ended while a look was in hand"
        made = (found.looks.at(two[0]), found.looks.at(two[1]))
        assert f"work: violation {two[0]}: later_round" not in one.lines
        release.set()
        await asyncio.wait_for(running, LIMIT)
        assert running.exception() is None
        # The look in hand was finished, and its line stands before the
        # worker's last, which is S2's.
        assert one.lines[-2:] == [
            f"work: violation {two[0]}: later_round",
            "work: stopped after 0 passes",
        ]
        assert (found.looks.at(two[0]), found.looks.at(two[1])) == made
        assert not await has_a_schedule(client, company)
        for each in two:
            assert await runs(client, each)
            history = await history_of(client, each)
            # The look in hand was finished and its result recorded.
            assert kinds_of(history).count("ACTIVITY_TASK_COMPLETED") == (
                found.looks.at(each)
            )
        runs_before = {each: await runs_of(client, each) for each in two}

        # The next worker of the company carries them on.
        later = started(server, ("close",), interval=NEVER_DUE, company_id=company)
        after = with_a_follower(later, violations=two)
        later.run()
        await looked(after, two[0], 2)
        await looked(after, two[1], 2)
        for each in two:
            assert await runs_of(client, each) == runs_before[each]
        assert "work: violations: following 2" in later.lines

    play_following(scene)


def test_one_pass_follows_no_violation(server: str) -> None:
    """protects=a worker with `--once` is S2's in what it starts: it
    builds no SDK worker for the company's queue, reads no violation to
    follow and starts no course, also where it is handed a follower
    (criterion 13; the spec's decision 3);
    fails_when=a worker that makes one pass begins its follower, reads
    the violations to follow, starts a course or prints a line of this
    piece;
    no_claim=the command hands a worker with `--once` no follower at
    all, which the command's own test holds; here one is handed to show
    that the one pass does not begin it.
    """

    async def scene() -> None:
        violation = uuid4()
        one = started(server, ("close", "invoice"))
        found = with_a_follower(one, violations=[violation])
        await asyncio.wait_for(one.carrier.run(), LIMIT)
        assert one.lines == ["work: stopped after 1 passes"]
        assert found.readings == [] and found.looks.calls == []
        client = await Client.connect(server)
        assert await status_of(client, violation) is None

    play_following(scene)


def test_a_worker_with_no_violation_to_follow_is_as_it_was(server: str) -> None:
    """protects=a worker on a schedule whose company has no violation to
    follow starts no course and prints no line of this piece: what it
    prints is exactly what a worker with no follower prints (criterion
    13);
    fails_when=a worker whose reading gives no violation prints
    `work: violations: following 0` or any other line of the piece,
    starts a workflow on the company's queue, or its last line is not
    S2's;
    no_claim=the step of the pass and the reading are the tests' own;
    `scripts/check_work.sh` shows the same with the real command.
    """

    async def scene() -> None:
        one = started(server, ("close",), interval=NEVER_DUE)
        found = with_a_follower(one, violations=[])
        running = one.run()

        async def read_thrice() -> bool:
            return len(found.readings) >= 3

        await until(read_thrice, "three rounds of starting")
        client = await Client.connect(server)
        on_the_queue = [
            execution.id
            async for execution in client.list_workflows(
                f"TaskQueue = '{courses_queue_of(one.company_id)}'"
            )
        ]
        assert on_the_queue == []
        one.stop.set()
        await asyncio.wait_for(running, LIMIT)
        assert one.lines == ["work: stopped after 0 passes"]

    play_following(scene)


class NeverBegins(Follower):
    """A follower whose beginning raises."""

    async def begin(self, client: Client) -> None:
        raise RuntimeError(f"no worker for the courses, said {A_NAME}")


def cannot_be_built(client: Client, **handed: Any) -> Any:
    """Stands in for what builds the SDK's worker of the courses: it
    raises, with a text of two lines."""
    raise RuntimeError(f"no worker for the courses,\nsaid {A_NAME}")


@pytest.mark.parametrize("fails", ["as it begins", "as its SDK worker is built"])
def test_a_follower_that_cannot_begin_ends_the_worker_with_its_line(
    server: str, fails: str
) -> None:
    """protects=a worker whose follower cannot begin does not go on as
    if it followed, and says what happened: it prints one line with the
    class and the text of what was raised, then its last line, and ends
    with the line that the courses' worker could not be started, which
    is not the line of a server that gives no answer; and it leaves the
    schedule for the next worker (the spec's "The worker"; the round of
    repairs of S3, C1);
    fails_when=a `begin` that raises, or the product's own `begin` whose
    SDK worker cannot be built, is passed over; what was raised is
    printed nowhere, without its class or without its text, on more than
    one line, or after the worker's last line; the worker ends with the
    error itself, with a line that holds the error's text, or with S2's
    line `work: Temporal gives no answer: stopping`; its last line is
    not printed; a round of starting is made all the same; or the
    schedule it made is deleted;
    no_claim=the first follower is the test's own, which raises as it
    begins; the second is the product's, handed what cannot build its
    SDK worker. The text of what was raised goes to the worker's output
    and nowhere else: nothing is started that Temporal could hold it in.
    """

    async def scene() -> None:
        one = started(server, ("close",), interval=NEVER_DUE)
        if fails == "as it begins":
            one.carrier.follower = NeverBegins(work=one.carrier.work)
            readings: list[UUID] = []
        else:
            found = with_a_follower(
                one, violations=[uuid4()], new_worker=cannot_be_built
            )
            readings = found.readings
        with pytest.raises(CommandError) as ended:
            await asyncio.wait_for(one.carrier.run(), LIMIT)
        assert str(ended.value) == NOT_FOLLOWING != STOPPING
        assert NOT_FOLLOWING == (
            "work: violations: the courses' worker could not be started: stopping"
        )
        assert one.lines == [
            (
                f"{COURSES_WORKER_NOT_STARTED}: RuntimeError: no worker for the "
                f"courses, said {A_NAME}"
            ),
            "work: stopped after 0 passes",
        ]
        assert readings == []
        client = await Client.connect(server)
        assert await has_a_schedule(client, one.company_id)
        await client.get_schedule_handle(f"work-{one.company_id}").delete()

    play_following(scene)


class RaisesAsItRuns:
    """Stands in for the SDK's worker of the courses: its run() raises at
    once, as a worker's does whose server went for good."""

    def __init__(self, client: Client, **handed: Any) -> None:
        self.handed = handed
        self.shut_down = 0

    async def run(self) -> None:
        raise RuntimeError(f"the courses' worker failed, said {A_NAME}")

    async def shutdown(self) -> None:
        self.shut_down += 1


# serial: waits one second and then holds that the worker has not ended, which a
# worker starved by other tests would pass as well
@pytest.mark.serial
def test_a_courses_worker_that_stops_by_itself_is_said_once_and_the_passes_go_on(
    server: str,
) -> None:
    """protects=where the SDK worker of the courses ends by itself, the
    worker says what its run() raised, with its class and its text, and
    then, once, that no violation is followed until it is started again,
    and goes on carrying its passes out (the spec's "The worker"; the
    round of repairs of S3, C1);
    fails_when=the courses' worker ending by itself ends the worker of
    the passes; what its run() raised is not said, is said without its
    class or its text, more than once, or anywhere but directly before
    the line that no violation is followed; that line is said more than
    once or not at all; the rounds of starting go on; or the worker does
    not end well when it is then told to stop;
    no_claim=the courses' worker is the test's own, whose run raises at
    once; the passes' worker is the SDK's. The text goes to the worker's
    output alone.
    """

    async def scene() -> None:
        one = started(server, ("close",), interval=NEVER_DUE)
        found = with_a_follower(one, violations=[uuid4()], new_worker=RaisesAsItRuns)
        running = one.run()

        async def said() -> bool:
            return COURSES_WORKER_STOPPED in one.lines

        await until(said, "the worker to say that the courses' worker stopped")
        readings = len(found.readings)
        done, _ = await asyncio.wait({running}, timeout=1)
        assert not done, "the passes' worker ended with the courses' worker"
        assert len(found.readings) <= readings + 1
        one.stop.set()
        await asyncio.wait_for(running, LIMIT)
        assert running.exception() is None
        assert one.lines.count(COURSES_WORKER_STOPPED) == 1
        assert one.lines[-1] == "work: stopped after 0 passes"
        # What the courses' worker raised, with its class and its text,
        # once, directly before the line that no violation is followed.
        raised = (
            f"{COURSES_WORKER_RAISED}: RuntimeError: the courses' worker failed, "
            f"said {A_NAME}"
        )
        assert COURSES_WORKER_RAISED == "work: violations: the courses' worker raised"
        assert one.lines.count(raised) == 1
        assert one.lines.index(raised) + 1 == one.lines.index(COURSES_WORKER_STOPPED)
        assert [line for line in one.lines if A_NAME in line] == [raised]

    play_following(scene)


# --- The round of repairs: what a worker is built with, and how it ends --------------


class RunsUntilShutDown:
    """Stands in for an SDK worker: it keeps what it was built with, its
    run() ends when it is shut down, and it counts how often it was."""

    built: ClassVar[list["RunsUntilShutDown"]] = []

    def __init__(self, client: Client, **handed: Any) -> None:
        self.handed = handed
        self.shut_down = 0
        self.ended = False
        self._told = asyncio.Event()
        RunsUntilShutDown.built.append(self)

    async def run(self) -> None:
        await self._told.wait()
        self.ended = True

    async def shutdown(self) -> None:
        self.shut_down += 1
        self._told.set()


def test_a_worker_is_built_to_make_one_look_at_a_time(server: str) -> None:
    """protects=a worker makes one look at a time: the SDK worker of the
    courses is built with room for one activity and with an executor of
    one thread, so that neither a second look nor a proposing is made
    while one is in hand (the round of repairs of S3, B1; the spec's
    "The worker");
    fails_when=the follower hands what builds its SDK worker another
    number of activities at a time than one, an executor that is no pool
    of threads or has more threads than one, another task queue than the
    company's, another workflow than the course, other activities than
    the look and the proposing in that order, or anything beside those
    five;
    no_claim=what builds the SDK's worker is the test's own, which keeps
    what it was handed. That the SDK's worker then takes no second
    activity while one runs is the SDK's own; the test of a stop holds a
    look in hand and counts the looks made meanwhile.
    """

    async def scene() -> None:
        RunsUntilShutDown.built.clear()
        found = following(new_worker=RunsUntilShutDown)
        client = await Client.connect(server)
        await found.follower.begin(client)
        (of_the_courses,) = RunsUntilShutDown.built
        handed = of_the_courses.handed
        assert set(handed) == {
            "task_queue",
            "workflows",
            "activities",
            "activity_executor",
            "max_concurrent_activities",
        }
        assert handed["max_concurrent_activities"] == 1
        executor = handed["activity_executor"]
        assert isinstance(executor, ThreadPoolExecutor)
        assert executor._max_workers == 1
        assert handed["task_queue"] == found.queue
        assert handed["workflows"] == [ViolationCourse]
        assert [one.__name__ for one in handed["activities"]] == [
            "look_at_violation",
            "propose_violation_notice",
        ]

    play_following(scene)


# serial: a course is handed one second for every look and for the proposing
# here, and a look made beside other tests can take longer
@pytest.mark.serial
def test_a_proposing_that_times_out_decides_nothing_and_the_course_goes_on(
    server: str,
) -> None:
    """protects=a proposing whose activity fails all the same, by its
    timeout, which the server says and no function of the product,
    decides nothing: the course waits the look's own seconds and looks
    again (the round of repairs of S3, B3; the spec's "The workflow";
    worker rule 8);
    fails_when=a proposing that takes longer than the timeout the course
    was handed fails the course or its task, is tried a second time
    under the same schedule, is followed by another wait than the look's
    own, keeps the course from its next look, or is recorded as
    completed;
    no_claim=the timeout is one second here, handed to the course by the
    test, and the look's wait one second; the held proposing is let go
    once the server has said that it timed out, and what it then returns
    goes nowhere.
    """

    async def scene() -> None:
        violation = uuid4()
        release = threading.Event()
        proposes = Proposes(held=release)
        found = following(
            looks=Looks({str(violation): ["seen_again", "closed"]}), proposes=proposes
        )
        client = await Client.connect(server)
        await found.follower.begin(client)
        await started_by_the_test(client, found, violation, 1, 2)

        async def timed_out() -> bool:
            return "ACTIVITY_TASK_TIMED_OUT" in kinds_of(
                await history_of(client, violation)
            )

        await until(timed_out, "the server to say that the proposing timed out")
        release.set()
        assert await ended_with(client, violation) == "closed"
        history = await history_of(client, violation)
        assert steps_of(history) == ["look", "propose", "wait 1s", "look"]
        assert kinds_of(history).count("ACTIVITY_TASK_TIMED_OUT") == 1
        assert kinds_of(history).count("ACTIVITY_TASK_STARTED") == 3
        assert results_of(history) == [["seen_again", 1], ["closed", 1]]
        for kind in (
            "ACTIVITY_TASK_FAILED",
            "WORKFLOW_TASK_FAILED",
            "WORKFLOW_EXECUTION_FAILED",
        ):
            assert kind not in kinds_of(history)
        assert proposes.of(violation) == 1
        assert patches_of(history) == [{"id": "proposes-a-notice", "deprecated": False}]

    play_following(scene)


def test_a_follower_hands_its_look_every_to_the_proposing_as_to_the_look(
    server: str,
) -> None:
    """protects=`--look-every` is the follower's for both activities: a
    worker started with it proposes at any hour, and a worker started
    without it only from 10:00 UTC, through a follower that began and
    not through an activity a test built for itself (the round of
    repairs of S3, B4; the spec's "The worker" and decision 6);
    fails_when=with a clock at 03:00 UTC, the course of a follower with
    `look_every` that met `seen_again` does not call the proposing, or
    its history holds another result of the proposing than `proposed`;
    or the course of a follower with none calls the proposing at that
    hour, holds another result of it than `not_now`, or waits another
    number of seconds after it than the twelve hours to 15:00 UTC;
    no_claim=the look and the proposing are the tests' own, and the
    clock stands still. The second course, whose next look is twelve
    hours off, is ended by the test.
    """

    def early() -> datetime.datetime:
        return at(3)

    async def scene() -> None:
        client = await Client.connect(server)
        day = datetime.date(2026, 6, 10)

        with_it = uuid4()
        quick = following(
            looks=Looks({str(with_it): ["seen_again", "closed"]}),
            look_every=1,
            clock=early,
        )
        await quick.follower.begin(client)
        await started_by_the_test(client, quick, with_it, LOOK_TIMEOUT, LOST_WAIT)
        assert await ended_with(client, with_it) == "closed"
        assert results_of(await history_of(client, with_it)) == [
            ["seen_again", 1],
            "proposed",
            ["closed", 1],
        ]
        assert quick.proposes.calls == [(str(with_it), day)]

        without = uuid4()
        daily = following(
            looks=Looks({str(without): ["seen_again"]}), look_every=None, clock=early
        )
        await daily.follower.begin(client)
        await started_by_the_test(client, daily, without, LOOK_TIMEOUT, LOST_WAIT)

        async def waits() -> bool:
            return "TIMER_STARTED" in kinds_of(await history_of(client, without))

        await until(waits, "the course to wait after its proposing")
        history = await history_of(client, without)
        assert steps_of(history) == ["look", "propose", "wait 43200s"]
        assert results_of(history) == [["seen_again", 43_200], "not_now"]
        assert daily.proposes.calls == []
        assert daily.lines == [
            f"work: violation {without}: seen_again",
            f"work: violation {without}: not_now",
        ]
        await end_course(client, without)

    play_following(scene)


class RaisesWhenTold:
    """Stands in for the SDK's worker of the passes: its run() raises
    once the test tells it to, as a worker's does whose server went for
    good, or once it is shut down."""

    built: ClassVar[list["RaisesWhenTold"]] = []

    def __init__(self, client: Client, **handed: Any) -> None:
        self.told = asyncio.Event()
        self.shut_down = 0
        RaisesWhenTold.built.append(self)

    async def run(self) -> None:
        await self.told.wait()
        raise RuntimeError("the poll of the passes' worker failed for good")

    async def shutdown(self) -> None:
        self.shut_down += 1
        self.told.set()


# serial: waits one second and then holds that the worker has not ended, which a
# worker starved by other tests would pass as well
@pytest.mark.serial
def test_a_passes_worker_that_ends_by_itself_ends_the_follower_before_the_last_line(
    server: str,
) -> None:
    """protects=where the SDK worker of the passes ends by itself, the
    worker ends its follower before it prints its last line: the look in
    hand is finished first, and no line of a look stands after `work:
    stopped after <n> passes` (the round of repairs of S3, B5; criterion
    12's last line);
    fails_when=a worker whose passes' SDK worker raised while a look was
    in hand prints its last line before that look has ended, ends before
    it, prints the look's line after its last line, or ends otherwise
    than with S2's line of a server that gives no answer; or it ends the
    course, or deletes the schedule, which is the next worker's to end;
    no_claim=the passes' worker is the test's own, whose run() raises
    when the test says; the courses' worker is the SDK's, and the look
    is the test's, held in hand until the test lets it go.
    """

    async def scene() -> None:
        RaisesWhenTold.built.clear()
        violation = uuid4()
        one = started(server, ("close",), interval=NEVER_DUE, new_worker=RaisesWhenTold)
        found = with_a_follower(one, violations=[violation])
        running = one.run()
        client = await Client.connect(server)
        await looked(found, violation, 2)

        # A look is held in hand, which gives another code than the last,
        # so that it is printed when it ends; and the passes' worker ends
        # by itself. What the look gives is set only once it is held: a
        # held look reads what it gives after its release, and a look
        # that was begun before the holding gives what the looks gave
        # before, which prints no line.
        release = threading.Event()
        found.looks.held[str(violation)] = release

        async def in_hand() -> bool:
            return str(violation) in found.looks.holding

        await until(in_hand, "a look to be in hand")
        found.looks.codes[str(violation)] = ["later_round"]
        (of_the_passes,) = RaisesWhenTold.built
        of_the_passes.told.set()
        done, _ = await asyncio.wait({running}, timeout=1)
        assert not done, "the worker ended while a look was in hand"
        assert "work: stopped after 0 passes" not in one.lines
        release.set()
        with pytest.raises(CommandError) as ended:
            await asyncio.wait_for(running, LIMIT)
        assert str(ended.value) == STOPPING
        assert one.lines[-2:] == [
            f"work: violation {violation}: later_round",
            "work: stopped after 0 passes",
        ]
        assert of_the_passes.shut_down >= 1
        # The course and the schedule are left for the next worker: here
        # the test ends both.
        assert await runs(client, violation)
        assert await has_a_schedule(client, one.company_id)
        await client.get_schedule_handle(f"work-{one.company_id}").delete()
        found.violations.clear()
        await end_course(client, violation)

    play_following(scene)


class CannotBeShutDown:
    """Stands in for the SDK's worker of the passes where the worker's
    own code has a fault: its run() ends at once, and every shutdown of
    it raises."""

    def __init__(self, client: Client, **handed: Any) -> None:
        self.handed = handed

    async def run(self) -> None:
        return None

    async def shutdown(self) -> None:
        raise TypeError("a fault of the worker's own code")


def test_the_follower_is_ended_however_the_passes_ended(server: str) -> None:
    """protects=the follower's SDK worker is ended however the passes
    ended, a fault of the worker's own code among it, and is not left to
    be cancelled with the event loop, where a worker that is cancelled
    and not stopped can hang the process (the round of repairs of S3,
    B6; worker rule 12's reason);
    fails_when=a worker whose passes' SDK worker ended by itself and then
    raised as it was shut down leaves its follower's SDK worker running:
    that worker is not shut down, is shut down more than once, or its
    run() has not ended when the worker's own run has; the fault itself
    is swallowed; or a second end of the follower shuts it down again;
    no_claim=both SDK workers are the test's own: the passes' ends at
    once and raises at every shutdown, and the courses' keeps what it
    was built with and counts its shutdowns. That the SDK's own worker
    finishes the look in hand as it is shut down is the test of a stop.
    """

    async def scene() -> None:
        RunsUntilShutDown.built.clear()
        one = started(
            server, ("close",), interval=NEVER_DUE, new_worker=CannotBeShutDown
        )
        found = with_a_follower(one, violations=[], new_worker=RunsUntilShutDown)
        with pytest.raises(TypeError, match="a fault of the worker's own code"):
            await asyncio.wait_for(one.carrier.run(), LIMIT)
        (of_the_courses,) = RunsUntilShutDown.built
        assert of_the_courses.shut_down == 1
        assert of_the_courses.ended
        await found.follower.end()
        assert of_the_courses.shut_down == 1
        client = await Client.connect(server)
        assert await has_a_schedule(client, one.company_id)
        await client.get_schedule_handle(f"work-{one.company_id}").delete()

    play_following(scene)
