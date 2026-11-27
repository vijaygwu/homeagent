"""Asks the app beside it, at 127.0.0.1, what a host's edge would ask it.

    python -m homeagent.probe --closed-port Q
    python -m homeagent.probe --port P --closed-port Q --host H --origin O

The first form exits 0 only when nothing listens on port Q.
scripts/check_prod.sh uses it ten seconds after it started the app with
nothing migrated, to show that the app is waiting and not serving.

The second exits 0 only when all five of these hold, and prints one line
for each:

1. `GET /api/auth/csrf` on port P, with the host H, answers 204 and sets
   `csrftoken`.
2. `POST /api/auth/login` with that host, that cookie, its token in
   `X-CSRFToken`, `Origin: O` and a made-up email and password answers 401:
   the forgery check let it through, and sign-in knows no such person.
3. The same with an origin that is listed nowhere answers 403 with the body
   `{"error": "csrf_failed"}`, and not the 403 of a locked address.
4. `HEAD /` with the host H answers 200 with `text/html` and not one byte
   after the headers. It is sent on a plain socket and read to the end,
   since a client library would hide a body.
5. Nothing listens on port Q.

A browser on the laptop sends an origin that Django accepts without its
list of trusted origins, so that list would never be tried; this sends the
listed `https` origin over plain HTTP, as a request that came through a
host's edge has it. It sends no forwarded header. The email is made anew at
random on each run, so that five runs against one stack lock no address.

Standard library only: it runs in the production image, beside the app, and
loads no settings.
"""

import argparse
import http.client
import json
import socket
import sys
from collections.abc import Callable, Sequence
from http.cookies import CookieError, SimpleCookie
from secrets import token_hex

ADDRESS = "127.0.0.1"
# Seconds a connection or an answer may take.
TIMEOUT = 10
CSRF_PATH = "/api/auth/csrf"
LOGIN_PATH = "/api/auth/login"
COOKIE = "csrftoken"
# An origin no copy lists.
UNLISTED_ORIGIN = "https://not-listed.example"
CSRF_FAILED = {"error": "csrf_failed"}


class Wrong(Exception):
    """A check did not hold; the text says what was found."""


def csrf_token(port: int, host: str) -> str:
    """Check 1. Returns the token the cookie holds."""
    status, headers, _ = _ask("GET", CSRF_PATH, port, {"Host": host})
    if status != 204:
        raise Wrong(f"answered {status}, not 204")
    for value in headers.get_all("Set-Cookie") or []:
        try:
            cookie = SimpleCookie(value)
        except CookieError:
            continue
        if COOKIE in cookie and cookie[COOKIE].value:
            return cookie[COOKIE].value
    raise Wrong(f"answered 204 and set no {COOKIE}")


def sign_in(port: int, host: str, token: str, origin: str) -> tuple[int, bytes]:
    """A sign-in from `origin` with a made-up email and password, as a page
    of that origin would send it. Returns the status and the body."""
    body = json.dumps(
        {
            "email": f"probe-{token_hex(8)}@example.com",
            "password": f"made-up-{token_hex(16)}",
        }
    ).encode()
    headers = {
        "Host": host,
        "Origin": origin,
        "Cookie": f"{COOKIE}={token}",
        "X-CSRFToken": token,
        "Content-Type": "application/json",
    }
    status, _, answer = _ask("POST", LOGIN_PATH, port, headers, body)
    return status, answer


def listed_origin_passes(port: int, host: str, token: str, origin: str) -> None:
    """Check 2."""
    status, _ = sign_in(port, host, token, origin)
    if status != 401:
        raise Wrong(f"answered {status}, not 401")


def unlisted_origin_is_refused(port: int, host: str, token: str) -> None:
    """Check 3."""
    status, body = sign_in(port, host, token, UNLISTED_ORIGIN)
    if status != 403:
        raise Wrong(f"answered {status}, not 403")
    try:
        answer = json.loads(body)
    except ValueError:
        answer = None
    if answer != CSRF_FAILED:
        raise Wrong("answered 403 with another body than that of the forgery check")


def head_has_no_body(port: int, host: str) -> None:
    """Check 4, on a plain socket: everything the server sends is read."""
    request = f"HEAD / HTTP/1.1\r\nHost: {host}\r\nConnection: close\r\n\r\n"
    received = b""
    with socket.create_connection((ADDRESS, port), timeout=TIMEOUT) as connection:
        connection.sendall(request.encode("ascii"))
        while chunk := connection.recv(65536):
            received += chunk
    head, separator, after = received.partition(b"\r\n\r\n")
    if not separator:
        raise Wrong("the answer's headers do not end")
    lines = head.decode("iso-8859-1").split("\r\n")
    status = lines[0].split(" ")
    if len(status) < 2 or status[1] != "200":
        raise Wrong(f"answered {lines[0]!r}, not 200")
    types = [
        line.partition(":")[2].strip().lower()
        for line in lines[1:]
        if line.partition(":")[0].strip().lower() == "content-type"
    ]
    if len(types) != 1 or not types[0].startswith("text/html"):
        raise Wrong("answered 200 with another content type than text/html")
    if after:
        raise Wrong(f"{len(after)} bytes follow the headers")


def nothing_listens(port: int) -> None:
    """Check 5, and the whole of the first form."""
    try:
        connection = socket.create_connection((ADDRESS, port), timeout=TIMEOUT)
    except ConnectionRefusedError:
        return
    except OSError as exc:
        raise Wrong(f"the port neither took nor refused a connection: {exc}") from exc
    connection.close()
    raise Wrong("something listens there")


def _ask(
    method: str,
    path: str,
    port: int,
    headers: dict[str, str],
    body: bytes | None = None,
) -> tuple[int, http.client.HTTPMessage, bytes]:
    """One request on a connection of its own. The host is the header's:
    the address asked is always this machine's."""
    connection = http.client.HTTPConnection(ADDRESS, port, timeout=TIMEOUT)
    try:
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        return response.status, response.headers, response.read()
    finally:
        connection.close()


def run(checks: Sequence[tuple[str, Callable[[], object]]]) -> int:
    """Make each check in turn, printing one line for each. Returns the
    exit code: 0 only when every one held."""
    failed = 0
    for name, check in checks:
        try:
            check()
        except Wrong as wrong:
            failed += 1
            print(f"probe: FAILED: {name}: {wrong}", flush=True)
        except (OSError, http.client.HTTPException) as exc:
            failed += 1
            print(
                f"probe: FAILED: {name}: {type(exc).__name__}: {exc}",
                flush=True,
            )
        else:
            print(f"probe: ok: {name}", flush=True)
    return 1 if failed else 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m homeagent.probe",
        description="Ask the app at 127.0.0.1 what a host's edge would ask it.",
    )
    parser.add_argument("--port", type=int, help="the port the app listens on")
    parser.add_argument(
        "--closed-port",
        type=int,
        required=True,
        help="a port nothing may listen on",
    )
    parser.add_argument("--host", help="the host name the app is asked under")
    parser.add_argument("--origin", help="an origin the app lists as trusted")
    options = parser.parse_args(argv)
    closed = (
        f"nothing listens on port {options.closed_port}",
        lambda: nothing_listens(options.closed_port),
    )
    asked = (options.port, options.host, options.origin)
    if all(value is None for value in asked):
        return run([closed])
    if any(value is None for value in asked):
        parser.error("--port, --host and --origin are given together or not at all")
    port, host, origin = options.port, options.host, options.origin

    # The token of check 1, for checks 2 and 3. Without it neither is made.
    token: list[str] = []

    def held_token() -> str:
        if not token:
            raise Wrong(f"not asked: the app set no {COOKIE}")
        return token[0]

    listed = (
        f"a sign-in from the listed origin {origin} passes the forgery check "
        "and answers 401"
    )
    unlisted = (
        f"a sign-in from the unlisted origin {UNLISTED_ORIGIN} answers 403 csrf_failed"
    )
    return run(
        [
            (
                f"GET {CSRF_PATH} on port {port} answers 204 and sets {COOKIE}",
                lambda: token.append(csrf_token(port, host)),
            ),
            (
                listed,
                lambda: listed_origin_passes(port, host, held_token(), origin),
            ),
            (
                unlisted,
                lambda: unlisted_origin_is_refused(port, host, held_token()),
            ),
            (
                "HEAD / answers 200 with text/html and no byte of body",
                lambda: head_has_no_body(port, host),
            ),
            closed,
        ]
    )


if __name__ == "__main__":
    sys.exit(main())
