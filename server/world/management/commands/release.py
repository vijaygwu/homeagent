"""manage.py release: what a deploy runs before the app is of use. It
migrates the database as the owner role, loads the demo when it is asked
to, and ends (docs/specs/h1-demo-hosting.md).

The running app never holds the owner's password. This job does: it is the
same image as the app, run with other variables, and gone when it is done.

1. Without an `owner` alias in the settings nothing is migrated.
2. It waits until the database takes a connection as the owner role: a
   database with a volume is down for a short while when its service is
   deployed again, and this job may start in that while.
3. It takes a Postgres advisory lock on that connection and holds it until
   it ends, so that two releases never migrate or load at once.
4. `migrate --database owner`.
5. `load_demo`, when HA_DEMO_DATA is 1.
"""

import os
import time
from argparse import ArgumentParser
from collections.abc import Callable
from typing import Any

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import Error, connections

from world.management.commands.wait_for_migrations import (
    DEFAULT_TIMEOUT,
    INTERVAL,
    one_line,
)

OWNER = "owner"
# The one key every release locks: the eight letters HOMEAGNT, read as a
# number. An advisory lock is the database's own, so it is per database.
LOCK_KEY = 0x484F4D4541474E54
# What switches the demo's load on, read when the job runs.
DEMO_DATA = "HA_DEMO_DATA"

# Patched by the tests, which wait for nothing.
sleep = time.sleep
monotonic = time.monotonic


def connect() -> None:
    """Open the owner's connection and ask it one thing. Raises a database
    error when the database does not take it, whatever the reason."""
    connection = connections[OWNER]
    connection.ensure_connection()
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")


def try_lock() -> bool:
    """Take the release lock on the owner's connection, if no other
    connection holds it. It is the session's, not a transaction's: it stays
    until it is given back or the connection ends."""
    with connections[OWNER].cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_lock(%s)", [LOCK_KEY])
        (taken,) = cursor.fetchone()
    return bool(taken)


def unlock() -> None:
    """Give the release lock back."""
    with connections[OWNER].cursor() as cursor:
        cursor.execute("SELECT pg_advisory_unlock(%s)", [LOCK_KEY])


class Command(BaseCommand):
    help = (
        "Migrate the database as the owner role and, when HA_DEMO_DATA is "
        "1, load the demo. Waits for the database and for another release "
        "to end, 240 seconds in all unless --timeout says otherwise. "
        "Prints one line per step and exits 1 at the first that fails. "
        "Exits 1, migrating nothing, when HA_DB_OWNER_PASSWORD is not set."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)

    def handle(self, *args: Any, **options: Any) -> None:
        timeout: float = options["timeout"]
        # 1. Only a job that holds the owner's password migrates.
        if OWNER not in settings.DATABASES:
            raise CommandError(
                "release: HA_DB_OWNER_PASSWORD is not set, so the settings "
                "have no owner to migrate as; nothing was migrated"
            )
        # One span for both waits, counted from here.
        deadline = monotonic() + timeout
        # 2. The database.
        self._wait_for_database(deadline, timeout)
        self._say("the database takes a connection as the owner role")
        # 3. The lock.
        self._wait_for_lock(deadline, timeout)
        self._say("no other release is running: the lock is taken")
        try:
            # 4. The migrations.
            self._say("migrating as the owner role")
            self._step("migrate", lambda: self._call("migrate", database=OWNER))
            # 5. The demo.
            if os.environ.get(DEMO_DATA) == "1":
                self._say(f"{DEMO_DATA} is 1: loading the demo")
                self._step("load_demo", lambda: self._call("load_demo"))
            else:
                self._say(f"{DEMO_DATA} is not 1: no demo is loaded")
        finally:
            # Given back before the job returns, whatever the outcome, so
            # that it does not outlive the job on a connection that stays
            # open. When the connection is gone the lock went with it, and
            # the exit code stays that of the step.
            try:
                unlock()
            except Error:
                pass
        self._say("done")

    def _say(self, text: str) -> None:
        self.stdout.write(f"release: {text}")
        self.stdout.flush()

    def _call(self, command: str, **options: Any) -> None:
        """Run a command in this process. It prints where this one prints;
        handing it this command's own output would end each of its lines
        twice."""
        call_command(command, **options)

    def _step(self, name: str, run: Callable[[], None]) -> None:
        """Run one step. It fails when it raises an exception of any kind,
        a database's error as much as a CommandError, or exits with a code
        other than 0; the line then names the step and the error."""
        try:
            run()
        except SystemExit as stopped:
            if stopped.code not in (0, None):
                raise CommandError(
                    f"release: {name} failed: it exited with {stopped.code!r}"
                ) from stopped
        except Exception as error:
            raise CommandError(
                f"release: {name} failed: {type(error).__name__}: {one_line(error)}"
            ) from error

    def _wait_for_database(self, deadline: float, timeout: float) -> None:
        """Try every two seconds until the database takes a connection as
        the owner. Any failure to open it is waited out, a refused password
        among them, and the timeout is looked at between tries."""
        waiting = False
        while True:
            try:
                connect()
                return
            except Error as error:
                message = one_line(error)
                # The next try opens a new connection.
                try:
                    connections[OWNER].close()
                except Error:
                    pass
            if not waiting:
                self._say(f"waiting for the database: {message}")
                waiting = True
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise CommandError(
                    f"release: gave up after {timeout:g} seconds: the database "
                    f"takes no connection as the owner role: {message}; "
                    "nothing was migrated"
                )
            sleep(min(INTERVAL, remaining))

    def _wait_for_lock(self, deadline: float, timeout: float) -> None:
        """Try every two seconds until no other release holds the lock, up
        to the same deadline as the wait for the database."""
        waiting = False
        while True:
            try:
                if try_lock():
                    return
            except Error as error:
                raise CommandError(
                    "release: take the release lock failed: "
                    f"{type(error).__name__}: {one_line(error)}; nothing was "
                    "migrated"
                ) from error
            if not waiting:
                self._say("waiting for the lock: another release is running")
                waiting = True
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise CommandError(
                    f"release: gave up after {timeout:g} seconds: another "
                    "release is running; nothing was migrated"
                )
            sleep(min(INTERVAL, remaining))
