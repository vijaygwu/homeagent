"""Test support for the work that starts by itself
(docs/specs/s2-work-on-temporal.md, "Testing Plan"): a Temporal server of
a test file's own, and a wait on it for a state the test names.

Not a test module. A file that needs a server starts one once, for the
file, from the CLI's binary that `server/Dockerfile` copies into the
image, on ports the SDK chooses, so that two workers of pytest-xdist can
each run one. No test reaches the development stack's `temporal` service
or the network. This is the one place of the tests that starts a server.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable, Iterator
from datetime import timedelta

from temporalio.testing import WorkflowEnvironment

# The CLI's binary, as server/Dockerfile copies it into the image.
BINARY = "/usr/local/bin/temporal"
# How long a test waits on its own server for a state it names.
LIMIT = 30.0
# An interval for a worker whose schedule is to start no pass while a test
# runs: a hundred years, in seconds. A schedule's times are whole multiples
# of its interval from 1970, so an interval of an hour is due at the top
# of every hour, which a test can cross; this one is next due in 2070.
NEVER_DUE = 3_155_760_000


def a_server() -> Iterator[str]:
    """A Temporal server for one test file, started from the image's own
    binary, with no download, and given a minute to start: its address.
    It is shut down when the file's tests have run. A file makes a
    fixture of its own of it, of the scope `module`.

    The server is started in one event loop and used from others: each
    test runs its coroutine with `asyncio.run` and connects a client of
    its own to the address."""
    environment = asyncio.run(
        WorkflowEnvironment.start_local(
            dev_server_existing_path=BINARY,
            dev_server_startup_timeout=timedelta(minutes=1),
        )
    )
    yield environment.client.service_client.config.target_host
    asyncio.run(environment.shutdown())


async def until(
    check: Callable[[], Awaitable[bool]], what: str, limit: float = LIMIT
) -> None:
    """Wait on the test's own server until a state the test names holds,
    asking every tenth of a second, and fail at the limit."""
    began = time.monotonic()
    while not await check():
        assert time.monotonic() - began < limit, f"not within {limit} seconds: {what}"
        await asyncio.sleep(0.1)
