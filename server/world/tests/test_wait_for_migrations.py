"""manage.py wait_for_migrations, which the production image runs before
the server (H1-5).

Nothing here waits: the command's `sleep` and `monotonic` are replaced by
a clock that the test moves. The unapplied migration is a row the test
takes out of `django_migrations`, as the app role, inside the test's own
transaction. The absent table and the refused connection are imitated by
patching what the command asks the database through.
"""

from collections.abc import Callable
from io import StringIO

import pytest
from django.conf import settings as live_settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import OperationalError, connection, connections
from django.db.migrations.loader import MigrationLoader
from django.db.migrations.recorder import MigrationRecorder
from django.test.utils import CaptureQueriesContext
from pytest_django.fixtures import Settings

from world.management.commands import wait_for_migrations as command
from world.tests.loading import Ran

APPLIED = "wait_for_migrations: every migration is applied"
REFUSED = 'connection to server at "db", port 5432 failed: Connection refused'
WRONG_PASSWORD = (
    'connection failed: FATAL:  password authentication failed for user "homeagent_app"'
)
# As the command prints it: runs of spaces are one space.
WRONG_PASSWORD_ON_ONE_LINE = " ".join(WRONG_PASSWORD.split())


class Clock:
    """Stands in for the command's `monotonic` and `sleep`: sleeping moves
    the time on and takes none. `on_sleep` is called at each sleep with
    how many there have been."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []
        self.on_sleep: Callable[[int], None] = lambda count: None

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds
        self.on_sleep(len(self.sleeps))


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    clock = Clock()
    monkeypatch.setattr(command, "sleep", clock.sleep)
    monkeypatch.setattr(command, "monotonic", clock.monotonic)
    return clock


@pytest.fixture
def closes(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """A stand-in for the default connection's `close`, which counts: a
    real close inside the test's own transaction would stop every query
    after it. Each entry is how many asks had been made by then."""
    closed: list[int] = []
    monkeypatch.setattr(connections["default"], "close", lambda: closed.append(1))
    return closed


def run(*arguments: str) -> Ran:
    """Run the command as `manage.py` does: the exit status, and what it
    printed, the error's line included."""
    out = StringIO()
    try:
        call_command("wait_for_migrations", *arguments, stdout=out, stderr=out)
    except CommandError as exc:
        return Ran(exc.returncode, out.getvalue() + str(exc))
    return Ran(0, out.getvalue())


def scripted(monkeypatch: pytest.MonkeyPatch, answers: list[object]) -> list[int]:
    """Put a list of answers in place of what the command asks the database
    through: each is returned, or raised when it is an error. Returns the
    list that counts the asks."""
    asked: list[int] = []

    def ask() -> object:
        answer = answers[len(asked)]
        asked.append(1)
        if isinstance(answer, BaseException):
            raise answer
        return answer

    monkeypatch.setattr(command, "ask", ask)
    return asked


def waiting_lines(output: str) -> list[str]:
    lines = output.splitlines()
    assert all(line.startswith("wait_for_migrations: ") for line in lines)
    return [line for line in lines if line.startswith(command.WAITING)]


@pytest.mark.django_db
def test_wait_for_migrations(clock: Clock) -> None:
    """protects=the app does not serve before the database is ready, and
    does not wait for ever;
    fails_when=it exits 0 with a migration unapplied, does not say why it
    gave up, keeps asking a connection that has died, or runs on a hosted
    app that holds the owner's password;
    no_claim=the unapplied migration is a row taken out by the test; the
    hosted app is a settings override.
    """
    # The test is given the default database alone: a use of the owner
    # alias would fail it. Every migration is applied: it exits 0 at once.
    with CaptureQueriesContext(connection) as queries:
        ran = run()
    assert ran == Ran(0, APPLIED + "\n")
    assert clock.sleeps == []
    # It asked the database, and it wrote nothing to it.
    assert queries.captured_queries
    for query in queries.captured_queries:
        assert query["sql"].lstrip().upper().startswith("SELECT"), query["sql"]

    # One migration of the code is recorded as unapplied: a leaf, so that
    # nothing applied depends on it.
    recorder = MigrationRecorder(connection)
    app, name = min(MigrationLoader(connection).graph.leaf_nodes())
    recorder.record_unapplied(app, name)

    # It waits, asking every two seconds, and exits 0 once the migration is
    # recorded as applied: here, during the third wait.
    def apply_at_the_third_wait(count: int) -> None:
        if count == 3:
            recorder.record_applied(app, name)

    clock.on_sleep = apply_at_the_third_wait
    ran = run()
    assert ran.exit_code == 0
    assert ran.output.splitlines() == [
        f"{command.WAITING}: {command.UNAPPLIED}",
        APPLIED,
    ]
    assert clock.sleeps == [2.0, 2.0, 2.0]

    # Unapplied for good: at the timeout it exits 1, and its line says that
    # a migration is unapplied. The last ask is made at the timeout.
    recorder.record_unapplied(app, name)
    clock.on_sleep = lambda count: None
    clock.sleeps.clear()
    ran = run("--timeout", "1")
    assert ran.exit_code == 1
    assert ran.output.splitlines() == [
        f"{command.WAITING}: {command.UNAPPLIED}",
        f"wait_for_migrations: gave up after 1 seconds: {command.UNAPPLIED}",
    ]
    assert clock.sleeps == [1.0]

    # The default timeout is 240 seconds, asked every two.
    clock.sleeps.clear()
    ran = run()
    assert ran.exit_code == 1
    assert "gave up after 240 seconds" in ran.output
    assert clock.sleeps == [2.0] * 120


def test_wait_says_once_why_it_waits(
    monkeypatch: pytest.MonkeyPatch, clock: Clock, closes: list[int]
) -> None:
    """It prints one line when it starts to wait and one more each time the
    reason changes, and none for an ask whose reason is that of the ask
    before."""
    asked = scripted(
        monkeypatch,
        [
            command.UNAPPLIED,
            command.UNAPPLIED,
            command.NO_TABLE,
            command.NO_TABLE,
            command.NO_TABLE,
            OperationalError(REFUSED),
            OperationalError(WRONG_PASSWORD),
            command.UNAPPLIED,
            None,
        ],
    )
    ran = run()
    assert ran.exit_code == 0
    assert ran.output.splitlines() == [
        f"{command.WAITING}: {command.UNAPPLIED}",
        f"{command.WAITING}: {command.NO_TABLE}",
        # The second refusal has another message and the same reason.
        f"{command.WAITING}: {command.UNREACHABLE}: {REFUSED}",
        f"{command.WAITING}: {command.UNAPPLIED}",
        APPLIED,
    ]
    assert len(asked) == 9
    assert clock.sleeps == [2.0] * 8
    # Closed after each ask that could not reach the database, and only then.
    assert len(closes) == 2


def test_wait_closes_a_connection_that_died(
    monkeypatch: pytest.MonkeyPatch, clock: Clock
) -> None:
    """With an ask that is answered, then one that cannot reach the
    database, then one that is answered, it closes the default connection
    once, after the second, and exits 0: Django keeps a connection that
    has died, and the next ask must open a new one."""
    asked: list[int] = []
    closed_after: list[int] = []
    answers: list[object] = [
        command.UNAPPLIED,
        OperationalError("server closed the connection unexpectedly"),
        None,
    ]

    def ask() -> object:
        answer = answers[len(asked)]
        asked.append(1)
        if isinstance(answer, BaseException):
            raise answer
        return answer

    monkeypatch.setattr(command, "ask", ask)
    monkeypatch.setattr(
        connections["default"], "close", lambda: closed_after.append(len(asked))
    )
    ran = run()
    assert ran.exit_code == 0
    assert closed_after == [2]
    assert len(asked) == 3
    assert len(waiting_lines(ran.output)) == 2


@pytest.mark.parametrize(
    "has_table, reason, detail, closed",
    (
        # The table is absent: nothing is migrated yet.
        (False, command.NO_TABLE, "", 0),
        # The database refuses the connection.
        (OperationalError(REFUSED), command.UNREACHABLE, f": {REFUSED}", 3),
        # A refused password is waited out like any other refusal.
        (
            OperationalError(WRONG_PASSWORD),
            command.UNREACHABLE,
            f": {WRONG_PASSWORD_ON_ONE_LINE}",
            3,
        ),
    ),
    ids=("no table", "refused", "wrong password"),
)
def test_wait_gives_up_saying_why(
    monkeypatch: pytest.MonkeyPatch,
    clock: Clock,
    closes: list[int],
    has_table: object,
    reason: str,
    detail: str,
    closed: int,
) -> None:
    """At the timeout it exits 1 with one line that says which of the three
    it was waiting for and, when the database could not be reached, holds
    the database's last message. It never ends early: every ask up to the
    timeout is made."""
    asked: list[int] = []

    def stand_in(self: MigrationRecorder) -> bool:
        asked.append(1)
        if isinstance(has_table, BaseException):
            raise has_table
        return bool(has_table)

    monkeypatch.setattr(MigrationRecorder, "has_table", stand_in)
    ran = run("--timeout", "4")
    assert ran.exit_code == 1
    assert ran.output.splitlines() == [
        f"{command.WAITING}: {reason}{detail}",
        f"wait_for_migrations: gave up after 4 seconds: {reason}{detail}",
    ]
    # Asked at 0, 2 and 4 seconds, and not once more.
    assert len(asked) == 3
    assert clock.sleeps == [2.0, 2.0]
    assert len(closes) == closed


def test_wait_keeps_a_database_message_on_one_line(
    monkeypatch: pytest.MonkeyPatch, clock: Clock, closes: list[int]
) -> None:
    """A database's message of several lines is printed on one."""
    scripted(monkeypatch, [OperationalError("connection failed:\n  no route\nto host")])
    ran = run("--timeout", "0")
    assert ran.exit_code == 1
    message = f"{command.UNREACHABLE}: connection failed: no route to host"
    assert ran.output.splitlines() == [
        f"{command.WAITING}: {message}",
        f"wait_for_migrations: gave up after 0 seconds: {message}",
    ]


def test_wait_refuses_a_hosted_app_that_holds_the_owners_password(
    monkeypatch: pytest.MonkeyPatch, settings: Settings, clock: Clock
) -> None:
    """With the cookies Secure, which is to say under HA_HTTPS=1, and an
    `owner` alias in the settings, it exits 1 before it asks anything and
    names HA_DB_OWNER_PASSWORD. With the cookie setting off the same alias
    stops nothing, and neither do Secure cookies with no such alias."""
    # The tests' own environment holds the owner's password.
    assert "owner" in live_settings.DATABASES
    asked = scripted(monkeypatch, [None, None, None])

    settings.SESSION_COOKIE_SECURE = True
    ran = run()
    assert ran.exit_code == 1
    assert "HA_DB_OWNER_PASSWORD" in ran.output
    assert len(ran.output.splitlines()) == 1
    assert asked == []
    assert clock.sleeps == []

    settings.SESSION_COOKIE_SECURE = False
    assert run() == Ran(0, APPLIED + "\n")
    assert len(asked) == 1

    settings.SESSION_COOKIE_SECURE = True
    monkeypatch.delitem(live_settings.DATABASES, "owner")
    assert run() == Ran(0, APPLIED + "\n")
    assert len(asked) == 2
