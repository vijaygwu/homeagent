"""manage.py release, which a deploy runs before the app is of use (H1-6).

`migrate` and `load_demo` are stubs here: what is under test is who may
migrate, the two waits, the lock and what a failing step does. The
refusals of the database are imitated, and nothing waits: the command's
`sleep` and `monotonic` are a clock the test moves.

The lock is the database's own and belongs to a session, so a rollback
does not give it back. Every lock a test takes on a connection of its own
is given back with `pg_advisory_unlock` in a `finally`, so that the cases
pass in any order.
"""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from io import StringIO
from typing import Any

import pytest
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import InterfaceError, OperationalError, ProgrammingError, connections
from django.db.backends.base.base import BaseDatabaseWrapper

from world.management.commands import release as command
from world.tests.loading import Ran

REFUSED = 'connection to server at "db", port 5432 failed: Connection refused'
WRONG_PASSWORD = 'FATAL: password authentication failed for user "homeagent_owner"'
OTHER_RELEASE = "another release is running"
Step = tuple[str, dict[str, Any]]
MIGRATE: Step = ("migrate", {"database": "owner"})
LOAD_DEMO: Step = ("load_demo", {})

both_databases = pytest.mark.django_db(databases=["default", "owner"])


class Clock:
    """Stands in for the command's `monotonic` and `sleep`: sleeping moves
    the time on and takes none."""

    def __init__(self) -> None:
        self.now = 500.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


class Steps:
    """Stands in for `call_command`: `migrate` and `load_demo` are recorded
    and not run. `during` holds what to do while a step runs, by its name:
    raise, or look at the database."""

    def __init__(self) -> None:
        self.made: list[tuple[str, dict[str, Any]]] = []
        self.during: dict[str, Callable[[], None]] = {}

    def __call__(self, name: str, *args: Any, **options: Any) -> None:
        assert args == ()
        # The command hands its own output on to each step.
        assert options.pop("stdout") is not None
        assert options.pop("stderr") is not None
        self.made.append((name, options))
        if name in self.during:
            self.during[name]()


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    clock = Clock()
    monkeypatch.setattr(command, "sleep", clock.sleep)
    monkeypatch.setattr(command, "monotonic", clock.monotonic)
    return clock


@pytest.fixture
def steps(monkeypatch: pytest.MonkeyPatch) -> Steps:
    """The two steps as stubs, with HA_DEMO_DATA unset."""
    steps = Steps()
    monkeypatch.setattr(command, "call_command", steps)
    monkeypatch.delenv("HA_DEMO_DATA", raising=False)
    return steps


@pytest.fixture
def closes(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """A stand-in for the owner connection's `close`, which counts: the
    command closes the connection after a try that failed, so that the next
    opens a new one, and a real close inside the test's own transaction
    would stop every query after it."""
    closed: list[int] = []
    monkeypatch.setattr(connections["owner"], "close", lambda: closed.append(1))
    return closed


def run(*arguments: str) -> Ran:
    """Run the command as `manage.py` does: the exit status, and what it
    printed, the error's line included."""
    out = StringIO()
    try:
        call_command("release", *arguments, stdout=out, stderr=out)
    except CommandError as exc:
        return Ran(exc.returncode, out.getvalue() + str(exc))
    return Ran(0, out.getvalue())


def fail_with(error: BaseException) -> Callable[[], None]:
    def fail() -> None:
        raise error

    return fail


@contextmanager
def another_connection() -> Iterator[BaseDatabaseWrapper]:
    """A second connection to the test database, of the test's own, which
    is closed when the block ends."""
    other = connections["default"].copy()
    try:
        yield other
    finally:
        other.close()


def try_lock(connection: BaseDatabaseWrapper) -> bool:
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_lock(%s)", [command.LOCK_KEY])
        (taken,) = cursor.fetchone()
    return bool(taken)


def unlock(connection: BaseDatabaseWrapper) -> bool:
    """Give the lock back. False when the connection did not hold it."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_unlock(%s)", [command.LOCK_KEY])
        (held,) = cursor.fetchone()
    return bool(held)


def lock_is_free(other: BaseDatabaseWrapper) -> bool:
    """Whether a connection other than the release's takes the lock at
    once. It is given back at once, whatever happens."""
    taken = try_lock(other)
    if taken:
        assert unlock(other)
    return taken


def test_release_needs_the_owners_password(
    monkeypatch: pytest.MonkeyPatch, steps: Steps, clock: Clock
) -> None:
    """With no `owner` alias in the settings, as the running app has it,
    `release` exits 1, names HA_DB_OWNER_PASSWORD and migrates nothing. The
    test is given no database: the command asks none."""
    monkeypatch.delitem(settings.DATABASES, "owner")
    monkeypatch.setenv("HA_DEMO_DATA", "1")
    monkeypatch.setattr(command, "connect", fail_with(AssertionError("asked")))
    ran = run()
    assert ran.exit_code == 1
    assert "HA_DB_OWNER_PASSWORD" in ran.output
    assert len(ran.output.splitlines()) == 1
    assert steps.made == []
    assert clock.sleeps == []


@both_databases
def test_release_needs_the_owner_and_waits_for_the_database(
    monkeypatch: pytest.MonkeyPatch, steps: Steps, clock: Clock, closes: list[int]
) -> None:
    """protects=only a job that holds the owner's password migrates, a
    database that is restarting does not fail it, and two releases never
    run at once;
    fails_when=`release` migrates with no owner alias, gives up at the
    first refusal, runs while another holds the lock, or loads the demo
    unasked;
    no_claim=`load_demo` is a stub; the refusals are imitated.
    """
    real_connect = command.connect
    tries: list[int] = []

    def refused_twice() -> None:
        tries.append(1)
        if len(tries) <= 2:
            raise OperationalError(REFUSED if len(tries) == 1 else WRONG_PASSWORD)
        real_connect()

    # Refused twice, a refused password among them, and then accepted: it
    # says once that it is waiting, waits, and migrates. The demo is not
    # loaded: nothing asked for it.
    monkeypatch.setattr(command, "connect", refused_twice)
    ran = run()
    assert ran.exit_code == 0
    lines = ran.output.splitlines()
    assert all(line.startswith("release: ") for line in lines)
    assert lines[0] == f"release: waiting for the database: {REFUSED}"
    assert sum("waiting for the database" in line for line in lines) == 1
    assert lines[-1] == "release: done"
    assert len(tries) == 3
    assert clock.sleeps == [2.0, 2.0]
    assert steps.made == [MIGRATE]
    # After each try that failed the connection was closed, so that the
    # next opened a new one; it was closed at no other time.
    assert len(closes) == 2

    # Refused until the timeout: it exits 1 with the database's last
    # message in its line, having tried every two seconds, and migrates
    # nothing.
    steps.made.clear()
    clock.sleeps.clear()
    tries.clear()
    monkeypatch.setattr(command, "connect", fail_with(OperationalError(WRONG_PASSWORD)))
    ran = run("--timeout", "6")
    assert ran.exit_code == 1
    lines = ran.output.splitlines()
    assert lines[0] == f"release: waiting for the database: {WRONG_PASSWORD}"
    assert len(lines) == 2
    assert "gave up after 6 seconds" in lines[1]
    assert WRONG_PASSWORD in lines[1]
    assert clock.sleeps == [2.0, 2.0, 2.0]
    assert steps.made == []

    # While another connection holds the lock, it says so, waits out the
    # same span, and migrates nothing. Once the lock is let go, it runs.
    monkeypatch.setattr(command, "connect", real_connect)
    clock.sleeps.clear()
    with another_connection() as other:
        assert try_lock(other)
        try:
            ran = run("--timeout", "1")
            assert ran.exit_code == 1
            lines = ran.output.splitlines()
            assert sum("waiting for the lock" in line for line in lines) == 1
            assert OTHER_RELEASE in lines[-1]
            assert "gave up after 1 seconds" in lines[-1]
            assert clock.sleeps == [1.0]
            assert steps.made == []
        finally:
            assert unlock(other)
        ran = run("--timeout", "1")
        assert ran.exit_code == 0
        assert OTHER_RELEASE not in ran.output
        assert steps.made == [MIGRATE]
        assert lock_is_free(other)


@both_databases
def test_release_counts_one_span_for_both_waits(
    monkeypatch: pytest.MonkeyPatch, steps: Steps, clock: Clock, closes: list[int]
) -> None:
    """The timeout is one span, counted from the start of the wait for the
    database, and not a second one for the lock: after four seconds of
    refusals, a release given six waits two more for the lock."""
    real_connect = command.connect
    tries: list[int] = []

    def refused_twice() -> None:
        tries.append(1)
        if len(tries) <= 2:
            raise OperationalError(REFUSED)
        real_connect()

    monkeypatch.setattr(command, "connect", refused_twice)
    with another_connection() as other:
        assert try_lock(other)
        try:
            ran = run("--timeout", "6")
        finally:
            assert unlock(other)
    assert ran.exit_code == 1
    assert OTHER_RELEASE in ran.output.splitlines()[-1]
    assert "gave up after 6 seconds" in ran.output.splitlines()[-1]
    # Two waits for the database and one for the lock, six seconds in all.
    assert clock.sleeps == [2.0, 2.0, 2.0]
    assert steps.made == []


@both_databases
@pytest.mark.parametrize(
    "failing, error",
    (
        (None, None),
        ("migrate", CommandError("the migration failed")),
        ("load_demo", CommandError("the load failed")),
    ),
    ids=("ends well", "migrate fails", "load_demo fails"),
)
def test_release_holds_the_lock_while_it_runs_and_gives_it_back(
    monkeypatch: pytest.MonkeyPatch,
    steps: Steps,
    clock: Clock,
    failing: str | None,
    error: BaseException | None,
) -> None:
    """While `migrate` and `load_demo` run, another connection cannot take
    the lock; after any run, whether it ended well or not, another
    connection takes it at once."""
    monkeypatch.setenv("HA_DEMO_DATA", "1")
    with another_connection() as other:
        seen: dict[str, bool] = {}

        def look(name: str) -> Callable[[], None]:
            def during() -> None:
                seen[name] = lock_is_free(other)
                if name == failing and error is not None:
                    raise error

            return during

        steps.during = {"migrate": look("migrate"), "load_demo": look("load_demo")}
        assert lock_is_free(other)
        ran = run()
        assert lock_is_free(other)
    assert ran.exit_code == (0 if failing is None else 1)
    expected = [MIGRATE] if failing == "migrate" else [MIGRATE, LOAD_DEMO]
    assert steps.made == expected
    assert seen == {name: False for name, _ in expected}


@both_databases
@pytest.mark.parametrize(
    "value, loads",
    (
        ("1", True),
        (None, False),
        ("", False),
        ("0", False),
        ("true", False),
        ("yes", False),
        (" 1", False),
        ("11", False),
    ),
)
def test_release_loads_the_demo_exactly_when_asked(
    monkeypatch: pytest.MonkeyPatch,
    steps: Steps,
    clock: Clock,
    value: str | None,
    loads: bool,
) -> None:
    """It runs `load_demo`, after `migrate`, exactly when HA_DEMO_DATA is
    1, read from the environment when the job runs."""
    if value is not None:
        monkeypatch.setenv("HA_DEMO_DATA", value)
    ran = run()
    assert ran.exit_code == 0
    assert steps.made == ([MIGRATE, LOAD_DEMO] if loads else [MIGRATE])
    assert ran.output.splitlines()[-1] == "release: done"
    assert clock.sleeps == []


@both_databases
@pytest.mark.parametrize("step", ("migrate", "load_demo"))
@pytest.mark.parametrize(
    "error, shown",
    (
        (CommandError("it did not work"), "CommandError: it did not work"),
        # A database's error, as much as a CommandError.
        (
            ProgrammingError('relation "ledger_fund" does not exist'),
            'ProgrammingError: relation "ledger_fund" does not exist',
        ),
        (
            OperationalError("server closed\nthe connection"),
            "server closed the connection",
        ),
        (ValueError("not a number"), "ValueError: not a number"),
        # Should a command ever exit that way.
        (SystemExit(3), "exited with 3"),
    ),
    ids=("CommandError", "ProgrammingError", "OperationalError", "ValueError", "exit"),
)
def test_release_exits_1_at_the_step_that_fails(
    monkeypatch: pytest.MonkeyPatch,
    steps: Steps,
    clock: Clock,
    step: str,
    error: BaseException,
    shown: str,
) -> None:
    """It exits 1 at the first step that fails, whatever it raised, with a
    line that names the step and the error, and runs no step after it."""
    monkeypatch.setenv("HA_DEMO_DATA", "1")
    steps.during[step] = fail_with(error)
    ran = run()
    assert ran.exit_code == 1
    last = ran.output.splitlines()[-1]
    assert last.startswith(f"release: {step} failed: ")
    assert shown in last
    assert steps.made == ([MIGRATE] if step == "migrate" else [MIGRATE, LOAD_DEMO])
    assert "release: done" not in ran.output
    with another_connection() as other:
        assert lock_is_free(other)


@both_databases
def test_release_goes_on_after_a_step_that_exits_with_0(
    monkeypatch: pytest.MonkeyPatch, steps: Steps, clock: Clock
) -> None:
    """Only an exit with a code other than 0 is a failure."""
    monkeypatch.setenv("HA_DEMO_DATA", "1")
    steps.during["migrate"] = fail_with(SystemExit(0))
    ran = run()
    assert ran.exit_code == 0
    assert steps.made == [MIGRATE, LOAD_DEMO]


@both_databases
@pytest.mark.parametrize(
    "failing", (None, "migrate"), ids=("ends well", "migrate fails")
)
def test_release_keeps_the_steps_exit_code_when_the_unlock_fails(
    monkeypatch: pytest.MonkeyPatch, steps: Steps, clock: Clock, failing: str | None
) -> None:
    """With an unlock that raises because the connection is gone, the exit
    code is still the step's: the lock went with the connection."""
    real_unlock = command.unlock
    unlocks: list[int] = []

    def gone() -> None:
        unlocks.append(1)
        raise InterfaceError("connection already closed")

    monkeypatch.setattr(command, "unlock", gone)
    if failing is not None:
        steps.during[failing] = fail_with(CommandError("the migration failed"))
    try:
        ran = run()
    finally:
        # The connection is not gone here, so the lock is still held on it.
        real_unlock()
    assert unlocks == [1]
    if failing is None:
        assert ran.exit_code == 0
        assert ran.output.splitlines()[-1] == "release: done"
    else:
        assert ran.exit_code == 1
        assert ran.output.splitlines()[-1].startswith(f"release: {failing} failed: ")
    with another_connection() as other:
        assert lock_is_free(other)


@both_databases
def test_release_names_the_lock_when_asking_for_it_fails(
    monkeypatch: pytest.MonkeyPatch, steps: Steps, clock: Clock
) -> None:
    """A database's error while the lock is asked for exits 1, names the
    step and migrates nothing."""
    monkeypatch.setattr(
        command, "try_lock", fail_with(OperationalError("the connection is gone"))
    )
    ran = run()
    assert ran.exit_code == 1
    last = ran.output.splitlines()[-1]
    assert last.startswith("release: take the release lock failed: ")
    assert "the connection is gone" in last
    assert steps.made == []
