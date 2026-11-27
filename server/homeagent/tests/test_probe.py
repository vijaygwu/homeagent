"""The probe that scripts/check_prod.sh runs inside the app's container,
against a stand-in server that each test starts on a free port of
127.0.0.1 in its own process (H1-9). The real app is the script's to ask.
"""

import json
import socket
import threading
from collections.abc import Iterator
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from homeagent import probe

HOST = "prod-app"
LISTED = "https://prod-app"
TOKEN = "t0kenOfTheStandIn" * 2
PAGE = b"<!doctype html><title>stand-in</title>\n"


@dataclass
class Answers:
    """How the stand-in answers. The defaults are what the app should."""

    csrf_status: int = 204
    sets_cookie: bool = True
    listed_status: int = 401
    unlisted_status: int = 403
    unlisted_body: bytes = b'{"error": "csrf_failed"}'
    # What follows the headers of the answer to `HEAD /`.
    head_body: bytes = b""
    # The emails of the sign-ins that were asked, in order.
    emails: list[str] = field(default_factory=list)
    # What the probe sent that the app would not have got from an edge, or
    # did not send that a sign-in needs.
    faults: list[str] = field(default_factory=list)


class StandIn(ThreadingHTTPServer):
    answers: Answers


class Handler(BaseHTTPRequestHandler):
    server: StandIn

    def log_message(self, format: str, *args: object) -> None:
        """Nothing is written to the test's output."""

    def _send(self, status: int, body: bytes, headers: dict[str, str]) -> None:
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _check_request(self) -> None:
        answers = self.server.answers
        if self.headers.get("Host") != HOST:
            answers.faults.append(f"{self.command} {self.path}: host")
        forwarded = [
            name for name in self.headers if name.lower().startswith("x-forwarded")
        ]
        if forwarded or "Forwarded" in self.headers:
            answers.faults.append(f"{self.command} {self.path}: a forwarded header")

    def do_GET(self) -> None:
        answers = self.server.answers
        self._check_request()
        if self.path != "/api/auth/csrf":
            self._send(404, b"", {})
            return
        headers = {}
        if answers.sets_cookie:
            headers["Set-Cookie"] = f"csrftoken={TOKEN}; Path=/; SameSite=Lax"
        self._send(answers.csrf_status, b"", headers)

    def do_POST(self) -> None:
        answers = self.server.answers
        self._check_request()
        length = int(self.headers.get("Content-Length", "0"))
        try:
            body = json.loads(self.rfile.read(length))
        except ValueError:
            body = None
        if self.path != "/api/auth/login":
            self._send(404, b"", {})
            return
        if self.headers.get("Cookie") != f"csrftoken={TOKEN}":
            answers.faults.append("sign-in: the cookie")
        if self.headers.get("X-CSRFToken") != TOKEN:
            answers.faults.append("sign-in: the token")
        if self.headers.get("Content-Type") != "application/json":
            answers.faults.append("sign-in: the content type")
        if not isinstance(body, dict) or set(body) != {"email", "password"}:
            answers.faults.append("sign-in: the body")
        else:
            answers.emails.append(str(body["email"]))
        json_type = {"Content-Type": "application/json"}
        if self.headers.get("Origin") == LISTED:
            self._send(
                answers.listed_status, b'{"error": "invalid_credentials"}', json_type
            )
        else:
            self._send(answers.unlisted_status, answers.unlisted_body, json_type)

    def do_HEAD(self) -> None:
        self._check_request()
        if self.headers.get("Connection") != "close":
            self.server.answers.faults.append("HEAD: not asked to close")
        headers = {
            "Content-Type": "text/html; charset=utf-8",
            "Content-Length": str(len(PAGE)),
        }
        self._send(200, self.server.answers.head_body, headers)


@pytest.fixture
def stand_in() -> Iterator[StandIn]:
    """A server on a free port of 127.0.0.1, in a thread of this process,
    which answers as the app should until a test says otherwise."""
    server = StandIn(("127.0.0.1", 0), Handler)
    server.answers = Answers()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.fixture
def closed_port() -> int:
    """A port of 127.0.0.1 that nothing listens on: one the system gave out
    a moment ago and got back."""
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        port: int = taken.getsockname()[1]
    return port


def run_probe(port: int, closed: int) -> int:
    return probe.main(
        [
            "--port",
            str(port),
            "--closed-port",
            str(closed),
            "--host",
            HOST,
            "--origin",
            LISTED,
        ]
    )


def test_probe_passes_against_an_app_that_answers_rightly(
    stand_in: StandIn, closed_port: int, capsys: pytest.CaptureFixture[str]
) -> None:
    """With the stand-in answering as the app should, both forms exit 0, the
    second with one line for each of its five checks. The probe sends the
    host it was given, the cookie and its token, no forwarded header, and a
    made-up email at example.com that is another one at each run."""
    port = stand_in.server_address[1]
    assert probe.main(["--closed-port", str(closed_port)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines == [f"probe: ok: nothing listens on port {closed_port}"]

    assert run_probe(port, closed_port) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 5
    assert all(line.startswith("probe: ok: ") for line in lines)
    assert run_probe(port, closed_port) == 0

    answers = stand_in.answers
    assert answers.faults == []
    # Two sign-ins a run: the listed origin's, then the unlisted one's.
    assert len(answers.emails) == 4
    assert len(set(answers.emails)) == 4
    assert all(
        email.startswith("probe-") and email.endswith("@example.com")
        for email in answers.emails
    )
    # Neither the token nor a password is printed.
    printed = "\n".join(lines) + capsys.readouterr().out
    assert TOKEN not in printed
    assert "made-up-" not in printed


# One answer made wrong, the check whose line must say so, and how many of
# the five lines then say FAILED: without a token neither sign-in is asked.
WRONG = (
    ("csrf_status", 200, "GET /api/auth/csrf", 3),
    ("sets_cookie", False, "GET /api/auth/csrf", 3),
    ("listed_status", 403, "the listed origin", 1),
    ("unlisted_status", 401, "the unlisted origin", 1),
    ("unlisted_body", b'{"error": "locked"}', "the unlisted origin", 1),
    ("head_body", b"x", "HEAD /", 1),
)


@pytest.mark.parametrize("name, value, check, failures", WRONG)
def test_probe_fails_on_each_wrong_answer(
    stand_in: StandIn,
    closed_port: int,
    capsys: pytest.CaptureFixture[str],
    name: str,
    value: object,
    check: str,
    failures: int,
) -> None:
    """protects=when the running image answers wrongly, the check that asks
    it fails;
    fails_when=a wrong status, a missing cookie, a body after `HEAD` or an
    open port leaves the probe at exit 0;
    no_claim=a stand-in server answers; the real app is the script's to ask.
    """
    setattr(stand_in.answers, name, value)
    assert run_probe(stand_in.server_address[1], closed_port) == 1
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 5
    failed = [line for line in lines if line.startswith("probe: FAILED: ")]
    assert len(failed) == failures
    assert check in failed[0]
    assert len([line for line in lines if line.startswith("probe: ok: ")]) == (
        5 - failures
    )
    # What the probe sent was right all the same.
    assert stand_in.answers.faults == []


def test_probe_fails_when_something_listens_on_the_closed_port(
    stand_in: StandIn, closed_port: int, capsys: pytest.CaptureFixture[str]
) -> None:
    """Both forms exit 1, naming the port, when something listens on the
    port that is to be closed; and the second exits 1 when nothing listens
    on the port that is to be asked."""
    port = stand_in.server_address[1]
    assert probe.main(["--closed-port", str(port)]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 1
    assert lines[0].startswith(f"probe: FAILED: nothing listens on port {port}")

    assert run_probe(port, port) == 1
    lines = capsys.readouterr().out.splitlines()
    assert [line.startswith("probe: ok: ") for line in lines] == [True] * 4 + [False]
    assert lines[4].startswith(f"probe: FAILED: nothing listens on port {port}")

    # Nothing to ask: the four checks that ask fail, and the port that is
    # to be closed is closed.
    assert run_probe(closed_port, closed_port) == 1
    lines = capsys.readouterr().out.splitlines()
    assert [line.startswith("probe: FAILED: ") for line in lines] == [True] * 4 + [
        False
    ]


def test_probe_takes_all_three_of_port_host_and_origin_or_none(
    closed_port: int, capsys: pytest.CaptureFixture[str]
) -> None:
    """A port to ask with no host or origin is a mistake in the call, not a
    check that passes: the probe exits 2 and asks nothing."""
    with pytest.raises(SystemExit) as stopped:
        probe.main(["--port", "8080", "--closed-port", str(closed_port)])
    assert stopped.value.code == 2
    assert "probe: ok" not in capsys.readouterr().out
