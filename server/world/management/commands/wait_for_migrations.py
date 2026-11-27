"""manage.py wait_for_migrations: wait until the database holds every
migration of the code, and say so. The production image runs it before the
server (docs/specs/h1-demo-hosting.md).

A hosted app starts when a deploy starts, perhaps before the release job
has migrated. Every two seconds this asks the default database, as the app
role, whether every migration is applied, and waits while the database
cannot be reached, its `django_migrations` table does not exist, or a
migration is unapplied. It needs no owner alias and changes nothing.
"""

import time
from argparse import ArgumentParser
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import DEFAULT_DB_ALIAS, Error, connections
from django.db.migrations.executor import MigrationExecutor
from django.db.migrations.recorder import MigrationRecorder

# Seconds between two asks, and the seconds after which the command gives
# up unless it is told otherwise.
INTERVAL = 2.0
DEFAULT_TIMEOUT = 240.0
# What each line that says the command is waiting begins with.
# scripts/check_prod.sh looks for it in the app's log.
WAITING = "wait_for_migrations: waiting"

# The three reasons to wait, in the words the lines use.
UNREACHABLE = "the database cannot be reached"
NO_TABLE = "the database has no django_migrations table: nothing is migrated yet"
UNAPPLIED = "a migration of the code is not applied"

# Patched by the tests, which wait for nothing.
sleep = time.sleep
monotonic = time.monotonic


def ask() -> str | None:
    """Ask the default database whether every migration of the code is
    applied. Returns None when they are, and otherwise why not: `NO_TABLE`
    or `UNAPPLIED`. Raises a database error when the database cannot be
    reached: a connection that cannot be opened, whatever the reason."""
    connection = connections[DEFAULT_DB_ALIAS]
    if not MigrationRecorder(connection).has_table():
        return NO_TABLE
    executor = MigrationExecutor(connection)
    # What `migrate` would still have to apply to reach the code's leaves.
    if executor.migration_plan(executor.loader.graph.leaf_nodes()):
        return UNAPPLIED
    return None


def one_line(error: BaseException) -> str:
    """An error's message on one line: a database's may hold several."""
    return " ".join(str(error).split())


class Command(BaseCommand):
    help = (
        "Wait until every migration of the code is applied in the default "
        "database, asking every two seconds as the app role, and exit 0 "
        "with one line that says so. Exits 1 at the timeout, 240 seconds "
        "unless given, with one line that says what it was still waiting "
        "for. Exits 1 at once, asking nothing, on a hosted app that holds "
        "the owner's password. It changes nothing."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)

    def handle(self, *args: Any, **options: Any) -> None:
        timeout: float = options["timeout"]
        # A hosted app does not hold the owner's password, and this is the
        # app's own command: under HA_HTTPS=1 it refuses to start one that
        # does, before it asks anything.
        if settings.SESSION_COOKIE_SECURE and "owner" in settings.DATABASES:
            raise CommandError(
                "wait_for_migrations: HA_DB_OWNER_PASSWORD is set, and a "
                "hosted app must not hold the owner's password; nothing "
                "was asked"
            )
        deadline = monotonic() + timeout
        waiting_for: str | None = None
        while True:
            reason, detail = self._ask()
            if reason is None:
                self.stdout.write("wait_for_migrations: every migration is applied")
                return
            # One line when the wait starts and one each time its reason
            # changes, so that a host's log does not stay empty.
            if reason != waiting_for:
                self.stdout.write(f"{WAITING}: {reason}{detail}")
                self.stdout.flush()
                waiting_for = reason
            # The timeout is looked at between asks: an ask that is under
            # way is never cut short.
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise CommandError(
                    f"wait_for_migrations: gave up after {timeout:g} "
                    f"seconds: {reason}{detail}"
                )
            sleep(min(INTERVAL, remaining))

    def _ask(self) -> tuple[str | None, str]:
        """One ask: the reason to wait, or None, and for a database that
        cannot be reached its message, to follow the reason."""
        try:
            return ask(), ""
        except Error as error:
            # Django keeps a connection that has died, and would get the
            # same error from it for as long as the command runs: the next
            # ask must open a new one. It is closed at no other time.
            try:
                connections[DEFAULT_DB_ALIAS].close()
            except Error:
                pass
            return UNREACHABLE, f": {one_line(error)}"
