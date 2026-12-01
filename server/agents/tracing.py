"""Traces of the evals' `dev` runs, written to Braintrust by this project's
own code.

Each model call of a live run of an eval on the set named `dev` can be
written as one event to Braintrust (braintrust.dev), a hosted service for
reading LLM calls (docs/specs/t1-model-call-traces.md, and
docs/decision-logs/0052 for why it is done by hand). It is off unless a
Braintrust key is in the environment, never on a host, never in a test, and
never on for any set but `dev`: a trace is a way of reading, and a measured
set is spent by anyone reading it.

A traced run keeps each call in memory while it works and sends them once,
when its work is done. Until then nothing here opens a connection. A tracer
has three methods: `record` keeps a call, `missed` counts a call that could
not be noted, and `close` sends what was kept. `tracer_for_eval` decides
which run is traced, and a model gets a tracer by no other path.

No package of Braintrust's is used. The two requests of a send go out with
`httpx2`, which the image holds as a dependency of the model's SDK, on one
daemon thread that `close` waits on for at most `SEND_SECONDS`. So nothing
here can hold a process at its exit, and nothing here raises into a run.
The key is read from the environment when that thread starts. It goes into
one header, to one address, and is in no event, no line and no error.

Everything in an event is made-up data: the prompts and the replies of the
synthetic company's `dev` sets.
"""

import base64
import contextlib
import datetime
import hashlib
import json
import os
import re
import sys
import threading
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import TracebackType
from typing import Any, Final, Protocol, Self

import httpx2
from django.conf import settings

# The one set whose runs are traced. A set added later is not traced: the
# test below names this one.
TRACED_SET: Final = "dev"

KEY_VARIABLE: Final = "BRAINTRUST_API_KEY"
TESTING_VARIABLE: Final = "HA_TESTING"

# Braintrust's HTTP API, as its OpenAPI document named it on 2026-11-28. The
# address is fixed: the key goes nowhere else.
API_URL: Final = "https://api.braintrust.dev"
PROJECT_PATH: Final = "/v1/project"
INSERT_PATH: Final = "/v1/project_logs/{project_id}/insert"
# How the two calls are named in a line.
PROJECT_CALL: Final = "the project call"
INSERT_CALL: Final = "the insert call"

# The piece's one time limit: how long `close` waits for the send, and the
# socket time limit of each of its requests.
SEND_SECONDS: Final = 30.0
# The most bytes of one request's body. Braintrust's documentation gives no
# limit for this call; its own package sends at most 6 MiB.
MAX_BODY_BYTES: Final = 4_000_000
# How much of a refusal's body a line repeats.
REFUSAL_CHARACTERS: Final = 200
# A project's id, as it may go into a path: letters, digits and hyphens.
_PROJECT_ID = re.compile(r"[A-Za-z0-9-]+")

_BODY_OPEN: Final = b'{"events":['
_BODY_CLOSE: Final = b"]}"


# --- What is kept for a call ---------------------------------------------------


@dataclass(frozen=True)
class TracedAgent:
    """Whose call it is: the agent's name, the version of its fixed text
    and that text's hash, as the agent's tracked record holds it."""

    name: str
    prompt_version: str
    fixed_text_sha256: str


@dataclass(frozen=True)
class Call:
    """One model call that the spend guard reserved for, as it is kept:
    plain values copied when the call ended. Nothing of the SDK's objects is
    in it, and nothing that changes later."""

    # The spend ledger's id of the attempt.
    attempt: str
    agent: str
    prompt_version: str
    fixed_text_sha256: str
    model: str
    max_tokens: int
    effort: str
    # What the call was for, as the spend ledger records it.
    purpose: dict[str, str]
    # The system texts in order, and the user text, as they were handed to
    # the SDK. A user message that was sent as blocks is kept as blocks, by
    # `kept_user`: each text as it is, and of a picture its SHA-256 and the
    # case's id in the place of its data. No picture's bytes are kept.
    system: tuple[str, ...]
    user: str | tuple[dict[str, Any], ...]
    # The parsed output as JSON, or None.
    output: Any
    # Why a reply holds no output, when it holds none.
    no_output: str | None
    # For a call that raised: the error's class name, and the reason of an
    # error of this project's own. None for a call that returned.
    error: str | None
    stop_reason: str | None
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    # When the call started, in seconds since the epoch by the wall clock,
    # and how long it took, by the monotonic clock.
    started: float
    seconds: float


def kept_user(
    user: str | Sequence[Mapping[str, object]], purpose: Mapping[str, str]
) -> str | tuple[dict[str, Any], ...]:
    """A user message's content as a call keeps it. A text is kept as it
    is. Of blocks, a text block is kept as its text, and an image block
    holds, in the place of its data, the SHA-256 of the picture's bytes and
    the id of the case the call was made for, as the call's purpose names
    it: no picture's bytes are kept, so none is sent to the tracing
    service (docs/specs/m4-7-2-photograph-reading.md, "Tracing").

    Raises for a block that is neither: the call is then counted as one
    that could not be noted, and nothing of it is kept."""
    if isinstance(user, str):
        return user
    kept: list[dict[str, Any]] = []
    for block in user:
        if block["type"] == "text":
            kept.append({"type": "text", "text": block["text"]})
        elif block["type"] == "image":
            source: Any = block["source"]
            picture = base64.b64decode(source["data"], validate=True)
            kept.append(
                {
                    "type": "image",
                    "source": {
                        "type": source["type"],
                        "media_type": source["media_type"],
                        "sha256": hashlib.sha256(picture).hexdigest(),
                        "case": purpose.get("case"),
                    },
                }
            )
        else:
            raise ValueError("a block that is neither a text nor an image")
    return tuple(kept)


class Tracer(Protocol):
    """What a model needs of a tracer, and what an eval's run does with one
    when it ends."""

    def record(self, call: Call) -> None: ...

    def missed(self) -> None: ...

    def close(self) -> None: ...


# --- The event -----------------------------------------------------------------


def event_of(call: Call) -> dict[str, Any]:
    """One call as Braintrust is sent it: a row that is a trace of its own,
    with the spend ledger's attempt id as its three ids. It holds what the
    spec's table names and nothing else: no context, no tag and no cost."""
    prompt_tokens = call.input_tokens + call.cache_read_tokens + call.cache_write_tokens
    created = datetime.datetime.fromtimestamp(call.started, datetime.UTC)
    event: dict[str, Any] = {
        "id": call.attempt,
        "span_id": call.attempt,
        "root_span_id": call.attempt,
        "created": created.isoformat(timespec="microseconds"),
        "span_attributes": {"name": call.agent, "type": "llm"},
        "input": [
            *({"role": "system", "content": text} for text in call.system),
            {
                "role": "user",
                # A text, or the kept blocks: a picture is its SHA-256.
                "content": call.user if isinstance(call.user, str) else list(call.user),
            },
        ],
        "output": call.output,
        "metadata": {
            "model": call.model,
            "agent": call.agent,
            "prompt_version": call.prompt_version,
            "fixed_text_sha256": call.fixed_text_sha256,
            "max_tokens": call.max_tokens,
            "effort": call.effort,
            "purpose": call.purpose,
            "attempt": call.attempt,
            "stop_reason": call.stop_reason,
            "no_output": call.no_output,
        },
        "metrics": {
            "start": call.started,
            "end": call.started + call.seconds,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": call.output_tokens,
            "tokens": prompt_tokens + call.output_tokens,
            "prompt_cached_tokens": call.cache_read_tokens,
            "prompt_cache_creation_tokens": call.cache_write_tokens,
        },
    }
    if call.error is not None:
        event["error"] = call.error
    return event


def _json(value: Any) -> bytes:
    """A value as the bytes of a request's body: JSON in ASCII, so that its
    length in bytes is the length of its text."""
    return json.dumps(value, separators=(",", ":")).encode("ascii")


def _batches(events: list[bytes], max_body_bytes: int) -> list[list[bytes]]:
    """The events in order, shared out over requests: a request holds the
    events that fit in `max_body_bytes` of body, and at least one."""
    batches: list[list[bytes]] = []
    size = 0
    for event in events:
        # A further event adds a comma and itself.
        if batches and size + 1 + len(event) <= max_body_bytes:
            batches[-1].append(event)
            size += 1 + len(event)
        else:
            batches.append([event])
            size = len(_BODY_OPEN) + len(event) + len(_BODY_CLOSE)
    return batches


def _insert_body(batch: list[bytes]) -> bytes:
    return _BODY_OPEN + b",".join(batch) + _BODY_CLOSE


# --- What is said ----------------------------------------------------------------


def _say(text: str) -> None:
    """One line to standard error. A line that cannot be written is lost:
    nothing here raises into a run."""
    with contextlib.suppress(Exception):
        print(f"tracing: {text}", file=sys.stderr, flush=True)


def _refusal_text(status: int, body: bytes, key: str) -> str:
    """What follows the status of a refusal in a line: a colon, a space and
    the start of the body, or nothing.

    For 401 and 403, where it is the key that was refused, nothing of the
    body is repeated. For any other status the text is made in this order:
    the key's value is taken out of the whole body, then only printable
    characters are kept, then the first 200 are taken. The key is taken out
    once more after the second step, in case the characters dropped there
    stood inside it."""
    if status in (401, 403):
        return ""
    text = body.decode("utf-8", errors="replace")
    if key:
        text = text.replace(key, "")
    text = "".join(character for character in text if character.isprintable())
    if key:
        text = text.replace(key, "")
    text = text[:REFUSAL_CHARACTERS]
    return f": {text}" if text else ""


# --- Sending -----------------------------------------------------------------------


class _Ended(Exception):
    """The send ends here. `why` is what the line says of it, or None when
    `close` had given up already and has its own reason."""

    def __init__(self, why: str | None) -> None:
        super().__init__()
        self.why = why


class _Swallowed:
    """A block whose errors go no further: `contextlib.suppress(Exception)`
    that also says what it suppressed. It keeps the error's class name and
    never its message: a message of the HTTP client can hold an address or
    a header's value."""

    def __init__(self) -> None:
        self.error: str | None = None

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        value: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool:
        if kind is None or not issubclass(kind, Exception):
            return False
        self.error = kind.__name__
        return True


@dataclass
class _Sending:
    """What the sending thread and `close` share. Everything but `call` is
    read and written under the lock."""

    lock: threading.Lock = field(default_factory=threading.Lock)
    # How many calls Braintrust has answered for with a row each.
    sent: int = 0
    # Why the send ended before everything was sent.
    why: str | None = None
    # Set by the thread when it has nothing more to do.
    finished: bool = False
    # Set by `close` when its wait is over: no further request is started.
    gave_up: bool = False
    # The call the thread is at, as a line names it. The thread's alone.
    call: str = PROJECT_CALL


class BraintrustTracer:
    """Keeps a run's calls and, when the run closes it, sends them to one
    Braintrust project as one event each.

    `record` and `missed` only keep and count: no client is built and no
    connection is opened before `close`. `close` sends once, waits at most
    `send_seconds`, says how it went in one line on standard error, and
    never raises. A second `close` does nothing.

    With HA_TESTING=1 in the process's environment it is built only with a
    transport handed to it. It reads the variable itself and not the
    setting, so that no test, whatever it sets, can build a tracer that
    could send.
    """

    def __init__(
        self,
        project: str,
        transport: httpx2.BaseTransport | None = None,
        *,
        send_seconds: float = SEND_SECONDS,
        max_body_bytes: int = MAX_BODY_BYTES,
    ) -> None:
        if os.environ.get(TESTING_VARIABLE) == "1" and transport is None:
            raise RuntimeError(
                "with HA_TESTING=1 a BraintrustTracer is built only with a "
                "transport handed to it, so that no test sends anything"
            )
        self._project = project
        self._transport = transport
        self._send_seconds = send_seconds
        self._max_body_bytes = max_body_bytes
        self._calls: list[Call] = []
        self._missed = 0
        self._closed = False

    def record(self, call: Call) -> None:
        """Keep one call. Nothing is sent."""
        self._calls.append(call)

    def missed(self) -> None:
        """Count one call that could not be noted."""
        self._missed += 1

    def close(self) -> None:
        """Send what was kept, once, and say how it went. Never raises."""
        if self._closed:
            return
        self._closed = True
        with contextlib.suppress(Exception):
            _say(self._sent_line())

    def _sent_line(self) -> str:
        """Send the kept calls and return the one line that says how many
        of them Braintrust took, and why not all when not all."""
        total = len(self._calls)
        sent: int = 0
        why: str | None = None
        if total:
            try:
                sent, why = self._send_and_wait(list(self._calls))
            except RuntimeError as exc:
                # The thread could not be started: nothing was sent.
                sent, why = 0, f"{PROJECT_CALL} failed ({type(exc).__name__})"
        if sent == total:
            line = f"{total} calls sent to Braintrust"
        else:
            line = f"{sent} of {total} calls sent to Braintrust; {why}"
        if self._missed:
            line += f"; {self._missed} calls could not be noted"
        return line

    def _send_and_wait(self, calls: list[Call]) -> tuple[int, str | None]:
        """Start the one sending thread and wait for it, at most
        `send_seconds`. Returns how many calls were sent when the wait
        ended, and why the send ended early, if it did.

        The thread is a daemon, so it holds no process at its exit. Once
        the wait is over it starts no further request; the request in
        flight may still land, so the count can be lower than what
        Braintrust holds."""
        state = _Sending()
        thread = threading.Thread(
            target=self._run, args=(calls, state), name="tracing-send", daemon=True
        )
        thread.start()
        thread.join(self._send_seconds)
        with state.lock:
            state.gave_up = True
            if state.finished:
                return state.sent, state.why
            return state.sent, f"not sent within {self._send_seconds:g} seconds"

    def _run(self, calls: list[Call], state: _Sending) -> None:
        """What the sending thread does: the send, with every way it can
        end turned into what the line says. Nothing leaves this thread but
        through `state`."""
        why: str | None = None
        swallowed = _Swallowed()
        with swallowed:
            try:
                self._send(calls, state)
            except _Ended as ended:
                why = ended.why
        if swallowed.error is not None:
            # A request that raised, or anything else that was not foreseen.
            why = f"{state.call} failed ({swallowed.error})"
        with state.lock:
            state.why = why
            state.finished = True

    def _send(self, calls: list[Call], state: _Sending) -> None:
        """The two calls of Braintrust's API, each request made once: the
        project by its name, then the events, in the order of the calls.
        The first request that fails ends the send."""
        # Read here, when the thread starts, and kept nowhere else.
        key = os.environ.get(KEY_VARIABLE, "")
        # Built for this alone. No variable of the environment shapes it,
        # and it follows no redirect: the key goes to no other address.
        client = httpx2.Client(
            base_url=API_URL,
            headers={"Authorization": f"Bearer {key}"},
            timeout=self._send_seconds,
            trust_env=False,
            follow_redirects=False,
            transport=self._transport,
        )
        with client:
            project = self._post(
                client, state, PROJECT_PATH, _json({"name": self._project}), key
            )
            project_id = project.get("id") if isinstance(project, dict) else None
            if not isinstance(project_id, str) or not _PROJECT_ID.fullmatch(project_id):
                # Any other id goes into no path, and nothing more is sent.
                raise _Ended(f"its reply to {PROJECT_CALL} was not the one expected")
            state.call = INSERT_CALL
            path = INSERT_PATH.format(project_id=project_id)
            events = [_json(event_of(call)) for call in calls]
            for batch in _batches(events, self._max_body_bytes):
                reply = self._post(client, state, path, _insert_body(batch), key)
                row_ids = reply.get("row_ids") if isinstance(reply, dict) else None
                if not isinstance(row_ids, list) or len(row_ids) != len(batch):
                    raise _Ended(f"its reply to {INSERT_CALL} was not the one expected")
                with state.lock:
                    state.sent += len(batch)

    def _post(
        self,
        client: httpx2.Client,
        state: _Sending,
        path: str,
        body: bytes,
        key: str,
    ) -> Any:
        """Make one request, once, and return the JSON of its reply. The
        reply must be 200 and JSON; anything else ends the send. No request
        is started once `close` has given up."""
        with state.lock:
            if state.gave_up:
                raise _Ended(None)
        response = client.post(
            path, content=body, headers={"Content-Type": "application/json"}
        )
        status = response.status_code
        if status != 200:
            raise _Ended(
                f"it answered {status} to {state.call}"
                f"{_refusal_text(status, response.content, key)}"
            )
        try:
            return json.loads(response.content)
        except ValueError:
            raise _Ended(
                f"its reply to {state.call} was not the one expected"
            ) from None


# --- Which run is traced -----------------------------------------------------------

# Under HA_TESTING, and only there, the tracer an eval's run on `dev` is
# given. A test sets it to a stand-in that keeps what it is handed. Left at
# None, no run under testing is traced.
testing_tracer: Tracer | None = None


def _would_be_traced() -> bool:
    """Whether a run on `dev` would be given a tracer now."""
    if settings.TESTING:
        return testing_tracer is not None
    return bool(os.environ.get(KEY_VARIABLE)) and bool(settings.BRAINTRUST_PROJECT)


def tracer_for_eval(set_name: str) -> Tracer | None:
    """The tracer for an eval's run on one set, or None for a run that is
    not traced. A model gets a tracer by no other path.

    Its first test is the set's name. A set that is not `dev` gives None,
    and nothing after that test can change it: no argument, no variable and
    no setting switches it off. Then: under HA_TESTING, as the settings
    read it, the tracer a test handed in, or None; with no Braintrust key,
    None; with a key and no project named, None, and it says so; otherwise
    a `BraintrustTracer` for the project.
    """
    if set_name != TRACED_SET:
        if _would_be_traced():
            _say(f"a run on {set_name} is never traced")
        return None
    if settings.TESTING:
        return testing_tracer
    if not os.environ.get(KEY_VARIABLE):
        return None
    project: str = settings.BRAINTRUST_PROJECT
    if not project:
        _say(
            f"{KEY_VARIABLE} is set and HA_BRAINTRUST_PROJECT is not; this run "
            "is not traced"
        )
        return None
    return BraintrustTracer(project)
