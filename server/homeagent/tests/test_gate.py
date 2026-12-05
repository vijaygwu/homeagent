"""The gate's own tests (docs/specs/g1-server-tests-side-by-side.md).

The server's tests run side by side, in workers of pytest-xdist, each on its
own copy of the test database, and a pass must mean what it meant when they
ran one after another. Five things hold that: a process reads the database
it must; the count refuses a run in which a test is missing, failed, skipped
or there twice; the lines that run pytest hold the options they must and no
other; every test that makes the one-second check is marked to run alone;
and no test file holds both a test that is rolled back and a test that
commits.

The third and the fourth read files as text. Where this file must name what it looks
for, the marker as a decorator, it writes it as a pattern, so that it holds
nowhere what it refuses in every other file.
"""

import ast
import inspect
import os
import re
import shlex
import threading
import tomllib
from pathlib import Path

import pytest
from django.db import connections

from conftest import EVERY_TEST
from homeagent.tests import gate_count

REPOSITORY = Path(__file__).resolve().parents[3]
SERVER = REPOSITORY / "server"


# --- A process reads its own database ----------------------------------------


def _database_and_role(alias: str) -> tuple[str, str]:
    """What the database itself says a connection of this thread reached."""
    with connections[alias].cursor() as cursor:
        cursor.execute("SELECT current_database(), current_user")
        row = cursor.fetchone()
    assert row is not None
    return (row[0], row[1])


@pytest.mark.django_db(databases=["default", "owner"])
def test_a_process_reads_the_database_it_must() -> None:
    """protects=a worker of the side-by-side run reads and writes its own
    copy of the test database, as both roles and from every thread, and a
    process that is no worker reads homeagent_test, so that no test meets
    another worker's rows or locks;
    fails_when=a connection of the app role, of the owner role or of a
    second thread reaches another database than `homeagent_test_<worker>`
    in a worker, or than homeagent_test outside one, a role is not the one
    its alias names, or the environment a child process would inherit names
    another database;
    no_claim=in a side-by-side run only the one worker that is handed this
    file runs it, and the other workers are held by the guard of
    `django_db_setup` in conftest.py, which looks at the settings and not
    at the database; the name is worked out here from PYTEST_XDIST_WORKER,
    as conftest.py does, so a worker that xdist names wrongly is not seen.
    """
    worker = os.environ.get("PYTEST_XDIST_WORKER")
    if worker is None:
        required = "homeagent_test"
    else:
        assert re.fullmatch(r"gw[0-9]+", worker)
        required = f"homeagent_test_{worker}"

    assert _database_and_role("default") == (required, "homeagent_app")
    assert _database_and_role("owner") == (required, "homeagent_owner")

    # A second thread has connections of its own, made when it first asks.
    seen: list[tuple[str, str]] = []

    def ask() -> None:
        try:
            seen.append(_database_and_role("default"))
            seen.append(_database_and_role("owner"))
        finally:
            connections.close_all()

    thread = threading.Thread(target=ask)
    thread.start()
    thread.join(30)
    assert not thread.is_alive()
    assert seen == [(required, "homeagent_app"), (required, "homeagent_owner")]

    assert os.environ["HA_DB_NAME"] == required


# --- The count ---------------------------------------------------------------

# Five tests, as `pytest --collect-only -q` names them. One id holds a space.
IDS = (
    "ledger/tests/test_first.py::test_one",
    "ledger/tests/test_first.py::test_two[the post]",
    "ledger/tests/test_first.py::test_two[the close]",
    "world/tests/test_second.py::test_three",
    "world/tests/test_second.py::test_four",
)


def _collection(ids: tuple[str, ...], says: int) -> str:
    """The output of a collection: a line for each test, an empty line, and
    pytest's own line."""
    return "\n".join(ids) + f"\n\n{says} tests collected in 0.12s\n"


def _record(ids: tuple[str, ...], holds: dict[str, str] | None = None) -> str:
    """A record as `--junitxml` writes it: a test case for each test, by its
    class name and its name. `holds` gives a test an element inside its
    case."""
    cases = []
    for test in ids:
        path, name = test.split("::", 1)
        classname = path.removesuffix(".py").replace("/", ".")
        inside = ""
        if holds is not None and test in holds:
            inside = f'<{holds[test]} message="made up">made up</{holds[test]}>'
        cases.append(
            f'<testcase classname="{classname}" name="{name}" time="0.010">'
            f"{inside}</testcase>"
        )
    return (
        '<?xml version="1.0" encoding="utf-8"?><testsuites name="pytest tests">'
        f'<testsuite name="pytest" tests="{len(ids)}" time="1.000">'
        + "".join(cases)
        + "</testsuite></testsuites>"
    )


def test_the_count_holds_what_passed_to_what_was_collected(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """protects=a side-by-side run passes only when every test that was
    collected passed in one of the two phases, once, so that a run in which
    a worker was lost and pytest still exited 0 does not pass the gate;
    fails_when=the count gives its line for a collection whose lines are
    not as many as pytest's own line says, for one test case fewer, for a
    failure, an error or a skip, for a test that is in both records while
    another is in neither, for a record that is missing, or, after an exit
    of 5, for a first record that does not hold every test; or it refuses
    one of the two runs in which all five passed;
    no_claim=the collection and the records are written by hand here, as
    pytest 9.2.0 writes them; that pytest writes one test case for every
    test of every worker is shown by the count of every real run, and what
    made a test pass is not looked at.
    """
    collection = tmp_path / "collected.txt"
    first = tmp_path / "side-by-side.xml"
    second = tmp_path / "serial.xml"

    def given(
        ids: tuple[str, ...] = IDS,
        says: int = 5,
        side_by_side: str | None = _record(IDS[:3]),
        one_after_another: str | None = _record(IDS[3:]),
    ) -> None:
        collection.write_text(_collection(ids, says))
        for record, text in ((first, side_by_side), (second, one_after_another)):
            record.unlink(missing_ok=True)
            if text is not None:
                record.write_text(text)

    def counted(serial_exit: int = 0) -> str:
        return gate_count.count(collection, first, second, serial_exit)

    def refused(serial_exit: int = 0) -> str:
        with pytest.raises(gate_count.Refused) as refusal:
            counted(serial_exit)
        return str(refusal.value)

    # Three passed side by side and two one after another.
    given()
    assert counted() == (
        "server tests: 5 collected, 3 passed side by side, 2 passed one after another"
    )
    # All five side by side, and no test is marked: the second run exited 5,
    # and its record is not read, whether it is there or not.
    given(side_by_side=_record(IDS), one_after_another=None)
    assert counted(5) == (
        "server tests: 5 collected, 5 passed side by side, 0 passed one after another"
    )
    given(side_by_side=_record(IDS), one_after_another="not a record")
    assert counted(5).startswith("server tests: 5 collected, 5 passed side by side")

    # The lines that name a test are not as many as pytest's own line says.
    given(says=6)
    assert "pytest's own line says 6" in refused()
    given(ids=IDS[:4], says=5)
    assert "names 4 tests on its lines" in refused()
    # One test case fewer, in the first record and then in the second.
    given(side_by_side=_record(IDS[:2]))
    assert "5 tests were collected, and 2 passed side by side" in refused()
    given(one_after_another=_record(IDS[3:4]))
    assert "and 1 one after another" in refused()
    # A failure, an error and a skip, in either record.
    for element in ("failure", "error", "skipped"):
        given(side_by_side=_record(IDS[:3], {IDS[1]: element}))
        assert f"holds a `{element}`" in refused()
        given(one_after_another=_record(IDS[3:], {IDS[4]: element}))
        assert f"holds a `{element}`" in refused()
    # One test in both records and another in neither: together still five.
    given(side_by_side=_record(IDS[:3]), one_after_another=_record(IDS[2:4]))
    assert "1 test cases are there twice" in refused()
    # The same test twice in one record.
    given(side_by_side=_record(IDS[:2] + IDS[:1]))
    assert "1 test cases are there twice" in refused()
    # The first record is missing; the second is, after an exit of 0.
    given(side_by_side=None)
    assert "run side by side is missing or cannot be read" in refused()
    given(one_after_another=None)
    assert "run one after another is missing or cannot be read" in refused()
    # A record that is no record.
    given(side_by_side="<testsuites>")
    assert "run side by side is missing or cannot be read" in refused()
    # An exit of 5, and the first record short of the five.
    given(side_by_side=_record(IDS[:4]), one_after_another=_record(IDS[4:]))
    assert "and 4 passed side by side and 0 one after another" in refused(5)
    # No other exit of the second run is taken.
    given()
    assert "exited 1" in refused(1)

    # As the script calls it: the line and exit 0, or the reason and exit 1.
    arguments = [str(collection), str(first), str(second)]
    capsys.readouterr()
    assert gate_count.main([*arguments, "0"]) == 0
    assert capsys.readouterr().out == (
        "server tests: 5 collected, 3 passed side by side, 2 passed one after another\n"
    )
    given(side_by_side=_record(()))
    assert gate_count.main([*arguments, "0"]) == 1
    printed = capsys.readouterr()
    assert printed.out == ""
    assert printed.err.startswith("server tests: REFUSED: 5 tests were collected")
    assert gate_count.main(arguments) == 2


# --- The gate's lines --------------------------------------------------------

# Where the collection's output and the two records are kept: outside
# server/, which a production image built on the laptop is given.
KEPT = "/repo/var/test-server/"
# The server's line of the target `test`. With JOBS=1 it is the line the
# target had before the tests ran side by side, character for character.
SERVERS_LINE = (
    "\t$(COMPOSE) run --rm -e HA_DB_NAME=homeagent_test -e HA_TESTING=1 "
    'tools sh -c "uv run ruff check . && uv run ruff format --check . && '
    "uv run mypy . && $(if $(filter 1,$(JOBS)),uv run pytest,"
    '/repo/scripts/test_server.sh $(JOBS))"\n'
)
# Tools that could work a number out of pytest's output.
COUNTING = {"wc", "grep", "awk", "sed", "expr", "bc", "cut", "tr", "nl", "tail"}


def _commands(script: str) -> list[str]:
    """The lines of a shell script that are not empty and not a comment."""
    lines = [line.strip() for line in script.splitlines()]
    return [line for line in lines if line and not line.startswith("#")]


def test_the_lines_that_run_pytest_hold_their_options_and_no_other() -> None:
    """protects=the gate runs every test once and takes its exit as it
    comes: one after another with no option at all, and side by side with
    the options that hand a file to one worker, keep the files in the order
    collected, replace no worker that died, refuse an unknown marker, when
    the tests are collected already, and write the two records, and with
    the count as the last word;
    fails_when=the Makefile runs pytest with an option or more than once,
    hands the number of workers to scripts/test_db.sh outside quotes, the
    script runs pytest on a fourth line, a line gains or loses an option,
    `-x` or one that runs a failure again among them, the second phase, a
    record or the count's call is taken out, a file is kept elsewhere, the
    script works a number out itself, or the pytest configuration's
    `addopts` is anything but the one option that keeps LangSmith's plugin
    out, or a second file could hold one;
    no_claim=the three files are read as text and nothing is run, so an
    option that reaches pytest another way, through PYTEST_ADDOPTS or a
    plugin, is not seen; that the lines do what their options say is
    shown by the runs the progress file records.
    """
    makefile = (REPOSITORY / "Makefile").read_text()
    # Once, and with nothing after it but the other branch of the choice.
    assert makefile.count("uv run pytest") == 1
    assert makefile.count(SERVERS_LINE) == 1
    assert '\t$(COMPOSE) run --rm tools /repo/scripts/test_db.sh "$(JOBS)"\n' in (
        makefile
    )

    script = (REPOSITORY / "scripts" / "test_server.sh").read_text()
    commands = _commands(script)
    assert [shlex.split(line) for line in commands if "pytest" in line] == [
        # The collection.
        ["uv", "run", "pytest", "--collect-only", "-q", "--strict-markers"]
        + [f">{KEPT}collected.txt", "||", "{"],
        # Side by side.
        ["uv", "run", "pytest", "-n", "$JOBS", "--dist", "loadfile"]
        + ["--no-loadscope-reorder", "--max-worker-restart", "0"]
        + ["--strict-markers", "-m", "not serial"]
        + [f"--junitxml={KEPT}side-by-side.xml"],
        # One after another.
        ["uv", "run", "pytest", "--strict-markers", "-m", "serial"]
        + [f"--junitxml={KEPT}serial.xml", "||", "serial=$?"],
    ]
    # The count is the last command, and is given the three files and the
    # exit of the run one after another.
    assert shlex.split(commands[-1]) == [
        "uv",
        "run",
        "python",
        "-m",
        "homeagent.tests.gate_count",
        f"{KEPT}collected.txt",
        f"{KEPT}side-by-side.xml",
        f"{KEPT}serial.xml",
        "$serial",
    ]
    # The script works no number out itself: it holds no tool that counts,
    # and its one sum is the seconds it took, which it prints as it ends.
    words = {word for line in commands for word in shlex.split(line)}
    assert not words & COUNTING
    assert [line for line in commands if "$((" in line] == [
        """trap 'echo "test_server: $(($(date +%s) - started)) seconds"' EXIT"""
    ]

    options = tomllib.loads((SERVER / "pyproject.toml").read_text())["tool"]["pytest"]
    assert options["ini_options"]["addopts"] == "-p no:langsmith_plugin"
    assert options["ini_options"]["markers"] == [
        "serial: cannot run beside other tests; run after them, one after another"
    ]
    # pytest reads its configuration from pyproject.toml alone.
    for folder in (SERVER, REPOSITORY):
        for name in ("pytest.ini", ".pytest.ini", "tox.ini", "setup.cfg"):
            assert not (folder / name).exists(), name


# --- The marker --------------------------------------------------------------

# The marker wherever a file names it, and the one way it may be written: as
# a decorator, on a line of its own.
NAMED = re.compile(r"mark\.serial\b")
WRITTEN = re.compile(r"@pytest\.mark\.serial")
# The first line of the comment a marker stands under: its reason.
REASON = re.compile(r"# serial: \S.*")
# What makes the one-second check: the constant, and the helpers that use
# it. A thread that other workers starved would pass that check as well, so
# no failure would ever show that such a test ran beside others.
ONE_SECOND = re.compile(
    r"\b(STILL_BLOCKED_AFTER|_race_for_the_association|_race_post_and_close"
    r"|_race_for_the_unit|_one_after_the_other|_held_then_second|_race)\b"
)
# The four tests of those files that make no such check, and are not held to
# the marker: three start no thread, and the fourth holds its thread only to
# the limit of thirty seconds, which fails loudly when it is broken.
LEFT_OUT = {
    "ledger/tests/test_real_commit.py": {
        "test_unbalanced_entry_cannot_commit",
        "test_lines_cannot_be_added_to_a_posted_entry",
        "test_database_refusal_inside_a_command_keeps_the_audit_entry",
    },
    "ledger/tests/test_close_real_commit.py": {
        "test_trial_balance_is_one_moment_of_the_database",
    },
}


# The tests of the tree that wait one second with `asyncio.wait` and then
# hold that something has not ended, written out: the second check must find
# these three and no other. A wait that is rewritten in a form the check
# does not see is then missing here and fails the gate's test, so that
# whoever rewrites it brings the check along.
WAITS_ONE_SECOND = {
    f"agents/tests/test_follow_temporal.py::{test}"
    for test in (
        "test_a_stop_leaves_the_courses_and_the_next_worker_carries_them_on",
        "test_a_courses_worker_that_stops_by_itself_is_said_once_and_the_passes_go_on",
        "test_a_passes_worker_that_ends_by_itself_ends_the_follower_before_the_last_line",
    )
}


def _is_the_marker(decorator: ast.expr) -> bool:
    """Whether a decorator is the marker `serial` of `pytest.mark`."""
    return (
        isinstance(decorator, ast.Attribute)
        and decorator.attr == "serial"
        and isinstance(decorator.value, ast.Attribute)
        and decorator.value.attr == "mark"
        and isinstance(decorator.value.value, ast.Name)
        and decorator.value.value.id == "pytest"
    )


def _tests(text: str) -> dict[str, ast.FunctionDef | ast.AsyncFunctionDef]:
    """The test functions of a file, by name. The suite has no test class."""
    return {
        node.name: node
        for node in ast.parse(text).body
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
        and node.name.startswith("test")
    }


def _waits_one_second(function: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """Whether a test function's syntax tree, the functions written inside
    it among it, holds a call of `asyncio.wait` with the keyword `timeout`
    given as the number 1."""
    for node in ast.walk(function):
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "wait"
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "asyncio"
        ):
            continue
        for keyword in node.keywords:
            if keyword.arg != "timeout" or not isinstance(keyword.value, ast.Constant):
                continue
            given = keyword.value.value
            if (
                isinstance(given, int | float)
                and not isinstance(given, bool)
                and given == 1
            ):
                return True
    return False


def test_a_marker_has_its_reason_and_the_one_second_check_has_the_marker() -> None:
    """protects=a test is taken out of the side-by-side run only in the open,
    by a decorator a reader finds, with its reason above it, and no test
    that asserts that a thread is still blocked after one second runs
    beside other workers, where a starved thread would pass it as well;
    nor does a test that waits one second with `asyncio.wait` and then
    holds that something has not ended, which a starved worker passes the
    same way;
    fails_when=a marker is written another way than as that decorator on a
    test function, stands under no comment that begins with `# serial:`
    and a reason, or a test function of a file under a `tests/` folder
    that names the constant or one of the six helpers carries no marker,
    but for the four named here; or, test by test and whatever its file
    names, a test function of a file under a `tests/` folder other than
    this one whose syntax tree holds a call of `asyncio.wait` with the
    keyword `timeout` given as the number 1 carries no marker; or the
    tests the second check finds, marked or not, are not exactly the three
    of `agents/tests/test_follow_temporal.py` written out in
    `WAITS_ONE_SECOND`: one more, or one of the three no longer found, as
    where its wait is rewritten in a form the check does not see, or the
    test is renamed or taken away, and the list is not brought to it;
    no_claim=the files are read as text; a new test that starts a race with
    a helper and a constant of its own is not found, and only a reader
    holds it to the marker; a marker set by code that does not write its
    name after `mark.` is not found either. The second check reads a
    test's syntax and sees that one call, written with the keyword and the
    number 1, in the test function or in a function written inside it. A
    wait of a second that is new to the tree and written another way, by
    a helper, by a name for the number or by another function than
    `asyncio.wait`, is still not found, and only a reader holds it to the
    marker: the list of three anchors the check on the waits the tree
    holds today, and on no wait that is yet to be written. That check
    holds a test and not its file: the other tests of such a file need no
    marker for it.
    """
    # The second check sees the wait it is for, in a function inside the
    # test as well, and no wait of another length.
    probes = _tests(
        "async def test_one_second():\n"
        "    async def scene():\n"
        "        await asyncio.wait({running}, timeout=1)\n"
        "async def test_the_limit():\n"
        "    await asyncio.wait({running}, timeout=LIMIT)\n"
        "async def test_ten_seconds():\n"
        "    await asyncio.wait({running}, timeout=10)\n"
        "async def test_another_wait():\n"
        "    await asyncio.wait_for(running, timeout=1)\n"
    )
    assert [test for test in probes if _waits_one_second(probes[test])] == [
        "test_one_second"
    ]

    held: set[str] = set()
    # The tests that wait one second, by file and name: every one the check
    # finds, and those among them that carry no marker.
    waits: set[str] = set()
    wait_unmarked: list[str] = []
    for path in sorted(SERVER.rglob("*.py")):
        name = path.relative_to(SERVER).as_posix()
        text = path.read_text()
        lines = text.splitlines()
        named = [at for at, line in enumerate(lines) if NAMED.search(line)]
        # This file names the constant and the helpers to look for them.
        makes_the_check = (
            "tests" in path.relative_to(SERVER).parts[:-1]
            and not path.samefile(__file__)
            and ONE_SECOND.search(text) is not None
        )
        # The second check is of every other file of tests. Only a file
        # that names the module can hold a call of its wait.
        may_wait = (
            "tests" in path.relative_to(SERVER).parts[:-1]
            and not path.samefile(__file__)
            and "asyncio" in text
        )
        if not named and not makes_the_check and not may_wait:
            continue
        tests = _tests(text)
        marked = {
            test: decorator.lineno
            for test, function in tests.items()
            for decorator in function.decorator_list
            if _is_the_marker(decorator)
        }

        for at in named:
            where = f"{name}:{at + 1}"
            # The decorator, on a line of its own, of a test function.
            assert WRITTEN.fullmatch(lines[at]), where
            assert at + 1 in marked.values(), where
            # Directly under a comment whose first line gives the reason.
            first = at
            while first > 0 and lines[first - 1].startswith("#"):
                first -= 1
            assert first < at, where
            assert REASON.fullmatch(lines[first]), where

        if makes_the_check:
            held.add(name)
            left_out = LEFT_OUT.get(name, set())
            assert left_out <= set(tests), name
            for test in tests:
                if test not in left_out:
                    assert test in marked, f"{name}::{test}"

        if may_wait:
            waiting = [
                test for test, function in tests.items() if _waits_one_second(function)
            ]
            waits.update(f"{name}::{test}" for test in waiting)
            wait_unmarked.extend(
                f"{name}::{test}" for test in waiting if test not in marked
            )

    # The four that are left out are tests of files that were read.
    assert set(LEFT_OUT) <= held
    # The check finds the three waits the tree holds, and no other: a wait
    # it no longer sees is missing here.
    assert waits == WAITS_ONE_SECOND
    # Test by test: none waits one second with `asyncio.wait` unmarked.
    assert wait_unmarked == []


# --- One kind of test in a file ----------------------------------------------

ROLLED_BACK = "is rolled back"
COMMITS = "commits"


def _real_transaction(
    transaction: bool = False,
    reset_sequences: bool = False,
    *others: object,
    **named: object,
) -> bool:
    """What the mark `django_db` says of the transaction, read from its
    arguments in the order pytest-django gives them."""
    return bool(transaction or reset_sequences)


def _asked_for(item: pytest.Function) -> set[str]:
    """The fixtures a test asks for itself, as an argument or with
    `usefixtures`, and those they ask for in turn. The fixtures every test
    is given unasked are not among them: one of pytest-django's own takes
    `django_db_blocker`, so `fixturenames` holds it for every test."""
    manager = item.session._fixturemanager
    names = list(inspect.signature(item.function).parameters)
    for marker in item.iter_markers("usefixtures"):
        names.extend(marker.args)
    asked: set[str] = set()
    while names:
        name = names.pop()
        definitions = manager.getfixturedefs(name, item)
        # An argument that a parameter fills is no fixture.
        if name not in asked and definitions:
            asked.add(name)
            names.extend(definitions[-1].argnames)
    return asked


def _kind(item: pytest.Item) -> str | None:
    """Whether a test is rolled back or commits, or None for one that cannot
    reach the database, worked out as pytest-django orders the tests: first
    those that take the database inside a transaction it rolls back, then
    those whose transaction is real, then all the others. A test of the
    first kind is rolled back. One of the second commits. One of the third
    commits when it asks for `django_db_blocker`, with which it can open
    the database outside any transaction that is rolled back for it."""
    if not isinstance(item, pytest.Function):
        return None
    fixtures = set(item.fixturenames)
    takes_the_database = "db" in fixtures
    real_transaction = bool(fixtures & {"transactional_db", "live_server"})
    marker = item.get_closest_marker("django_db")
    if marker is not None:
        takes_the_database = True
        real_transaction = real_transaction or _real_transaction(
            *marker.args, **marker.kwargs
        )
    if real_transaction:
        return COMMITS
    if takes_the_database:
        return ROLLED_BACK
    if "django_db_blocker" in _asked_for(item):
        return COMMITS
    return None


def test_no_test_file_holds_both_a_rolled_back_test_and_one_that_commits(
    request: pytest.FixtureRequest,
) -> None:
    """protects=no rolled-back test runs in a database after a test that
    committed there, side by side as one after another. One after another
    that is pytest-django's doing: it runs every rolled-back test before
    every other test. Side by side a worker runs each file whole, and its
    files in the order collected, so that order is kept only while no file
    mixes the two kinds: then every file that commits is collected after
    every file that holds a rolled-back test, and is handed out after it;
    fails_when=a test file of the collection holds both a test that
    pytest-django orders among the rolled-back tests and a test that
    commits: one whose transaction is real, or one that is ordered after
    them and asks for `django_db_blocker`, itself or through a fixture it
    asks for;
    no_claim=the kinds are worked out here from a test's marker and its
    fixtures, as pytest-django 4.14.0 orders by them, and not asked of it;
    which fixtures a test asks for itself is read from pytest's fixture
    manager, which pytest 9.2.0 keeps under a private name; a test that
    asks for the blocker is taken to commit, whatever it does with it; a
    test that reaches the database another way, from a child process of
    its own, is not seen; the files are those this run collected, so run
    alone this test looks at its own file and no other; the suite has no
    test class, and a class's tests are not looked at apart.
    """
    collected = request.config.stash[EVERY_TEST]
    # The collection is whole: this test is in it, though `-k` may have
    # left it the only one to run.
    assert request.node in collected

    kinds: dict[str, set[str]] = {}
    for item in collected:
        kind = _kind(item)
        if kind is not None:
            kinds.setdefault(item.nodeid.split("::")[0], set()).add(kind)
    # This file's own first test is rolled back, so the kinds are told.
    assert kinds[request.node.nodeid.split("::")[0]] == {ROLLED_BACK}

    assert sorted(name for name, found in kinds.items() if len(found) > 1) == []
