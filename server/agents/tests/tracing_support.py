"""Test support for the tracing of the evals' `dev` runs: a stand-in tracer
that keeps what it is handed and counts its closings, a transport that
stands in for Braintrust and says on which thread each request was made,
and the canned replies of Braintrust's two calls.

Not a test module. Nothing here sends anything.
"""

import json
import threading
from collections.abc import Callable

import httpx2

from agents.tests.support import Canned, CannedTransport
from agents.tracing import Call

# A marker that stands in for the Braintrust key. It must turn up in one
# header and nowhere else.
MARKER_BRAINTRUST_KEY = "sk-bt-marker-3f8a1c9e5d7b-never-a-real-key"
# A marker that stands in for the server's secret key.
MARKER_SECRET_KEY = "marker-secret-key-9b2e4d6f8a1c-never-a-real-secret"
# A made-up project, by name and by the id a canned reply gives it.
PROJECT = "a-made-up-project"
PROJECT_ID = "0f6d2c1a-7b3e-4c5d-9a8b-1e2f3a4b5c6d"


class StandInTracer:
    """Keeps the calls it is handed, counts the calls that could not be
    noted and counts its closings. It sends nothing. `at_close`, when a
    test hands one in, is called each time it is closed."""

    def __init__(self, at_close: Callable[[], None] | None = None) -> None:
        self.calls: list[Call] = []
        self.missed_calls = 0
        self.closings = 0
        self.at_close = at_close

    def record(self, call: Call) -> None:
        self.calls.append(call)

    def missed(self) -> None:
        self.missed_calls += 1

    def close(self) -> None:
        self.closings += 1
        if self.at_close is not None:
            self.at_close()


class RefusingTracer(StandInTracer):
    """A stand-in whose `record` raises."""

    def record(self, call: Call) -> None:
        raise RuntimeError("this tracer keeps nothing, on purpose")


class BraintrustTransport(CannedTransport):
    """Stands in for Braintrust: answers each request with the next canned
    reply, keeps what it was sent, and keeps the thread each request was
    made on. It opens no connection."""

    def __init__(self, *replies: Canned) -> None:
        super().__init__(*replies)
        self.threads: list[threading.Thread] = []

    def handle_request(self, request: httpx2.Request) -> httpx2.Response:
        self.threads.append(threading.current_thread())
        return super().handle_request(request)


def project_reply(project_id: object = PROJECT_ID) -> httpx2.Response:
    """Braintrust's reply to the project call: the project, with its id."""
    return httpx2.Response(200, json={"id": project_id, "name": PROJECT})


def rows_reply(request: httpx2.Request) -> httpx2.Response:
    """Braintrust's reply to an insert: one row id for each event."""
    events = json.loads(request.read())["events"]
    return httpx2.Response(200, json={"row_ids": [event["id"] for event in events]})
