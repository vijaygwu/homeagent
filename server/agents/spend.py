"""The spend guard: what stands between this project's code and the API's
bill.

Every call `AnthropicInvoiceModel` makes is reserved here before it is sent
and settled here when it is answered, and so is every call of
`AnthropicQuestionnaireModel`: the ledger is one, for both agents. Nothing here can promise a limit to
the cent, and it does not claim to: it cannot see what the provider adds to
a request before billing it, and it learns a call's price only after the
call. The hard limit is the one the founder sets on the API key's workspace
at the provider. This guard is a best effort in front of it, and calls are
made one at a time so that at most one call can be in flight when either
limit is reached.

The ledger is one file, only ever appended to, one JSON object per line:

- `reserved`: written before a request is sent, with an attempt id, the
  most the attempt can cost, the time, the model, the number of bytes of
  the request body, and what the call is for;
- `settled`: a reply arrived, with its cost, the four token counts the API
  reported and the bytes that were reserved for;
- `failed`: the API answered with an error, and the reservation stays as
  spent;
- `cleared`: the founder cleared a halt;
- `opening`: what was already spent when the file was started by hand.

What is spent and reserved is worked out by reading every line. An attempt
with a `reserved` line and neither `settled` nor `failed` is open: its
request may still be running at the provider. A `settled` line whose billed
input tokens are more than the bytes reserved for is a halt: the bound the
reservation rests on did not hold.

A request that holds a picture is reserved another way
(docs/specs/m4-7-2-photograph-reading.md, "The spend guard"): a picture is
billed by its size in pixels and not by its bytes. Its `reserved` line
holds three names more: `images`, how many pictures the body holds;
`image_bytes`, the bytes their base64 text takes in the body; and
`reserved_input_tokens`, the body's other bytes and one ceiling for each
picture, which is what the amount was worked out from. Such a line's
attempt is a halt when its billed input tokens are more than
`reserved_input_tokens`. A line without the name is judged by its bytes,
as it always was: a line is judged by what it holds, and no table is read
again for it.

All amounts are whole millionths of a dollar.
"""

import datetime
import fcntl
import json
import os
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Self

from agents.prices import (
    ImageCeiling,
    Price,
    UnknownImageCeiling,
    cost_micro,
    dollars_to_micro,
    image_tokens_of,
    micro_to_dollars,
    price_of,
    reserved_input_tokens,
    worst_case_micro,
)

LIMIT_VARIABLE = "HA_MODEL_SPEND_LIMIT_USD"
DEFAULT_LIMIT_USD = "60"
# The last tenth of the limit is never reserved against.
RESERVABLE_TENTHS = 9
# How long an attempt with no recorded end stops every further call. The
# provider gives no way to ask whether a request is still running, so the
# wait stands in for an answer.
OPEN_ATTEMPT_WAIT = datetime.timedelta(minutes=15)

Clock = Callable[[], datetime.datetime]


def utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


class SpendError(Exception):
    """The guard will not let a call be made, for a reason the caller
    prints. No request was sent for it."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class SpendLocked(SpendError):
    """Another run in this checkout holds the lock."""


class LedgerDamaged(SpendError):
    """A line of the ledger does not parse. A person repairs the file; the
    guard never starts again from zero."""


class LedgerMissing(SpendError):
    """There is no ledger, and the tracked record says money has been
    spent that this checkout's ledger does not know of."""


class OpenAttempt(SpendError):
    """An attempt with no recorded end is less than 15 minutes old."""


class SpendHalted(SpendError):
    """A reply was billed more input tokens than the bytes reserved for it,
    and the founder has not cleared it."""


class SpendRefused(SpendError):
    """The attempt's worst case would pass a limit. Nothing was written."""


class PictureRefused(SpendError):
    """A request holds a picture that cannot be reserved for: its model has
    no row in the table of pictures, or its body holds a block the guard
    cannot count. Nothing was written and nothing is sent."""


# --- Files ---------------------------------------------------------------------


def append_line(path: Path, entry: Mapping[str, Any]) -> None:
    """Add one line to an append-only file: written whole, and flushed to
    disk before this returns."""
    line = json.dumps(entry, sort_keys=True, separators=(",", ":")) + "\n"
    data = line.encode("ascii")
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        while data:
            data = data[os.write(descriptor, data) :]
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def has_a_line(path: Path) -> bool:
    """Whether a file exists and holds anything but blank space."""
    return path.exists() and path.read_bytes().strip() != b""


# --- The ledger, as read -------------------------------------------------------


@dataclass
class Attempt:
    """One attempt, as the ledger's lines describe it."""

    id: str
    amount_micro: int
    at: datetime.datetime
    model: str
    body_bytes: int
    purpose: dict[str, str]
    # Of the `settled` line, when there is one.
    cost_micro: int | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    reserved_bytes: int = 0
    failed: bool = False
    cleared: bool = False
    # Of the `reserved` line of a request that holds a picture: the body's
    # bytes that are no picture's, and one ceiling for each picture. None
    # for every other line.
    reserved_input_tokens: int | None = None

    @property
    def is_open(self) -> bool:
        """No reply and no error was recorded: the request may still be
        running at the provider."""
        return self.cost_micro is None and not self.failed

    @property
    def counts_micro(self) -> int:
        """What the attempt counts as spent: its cost once settled, and its
        whole reservation otherwise, because the bill is unknown."""
        return self.amount_micro if self.cost_micro is None else self.cost_micro

    @property
    def billed_input_tokens(self) -> int:
        """The input tokens the API billed, of all three kinds together."""
        return self.input_tokens + self.cache_read_tokens + self.cache_write_tokens

    @property
    def input_bound(self) -> int:
        """The most input tokens the reservation was for: what the
        attempt's own reserved line names as `reserved_input_tokens`, and
        the bytes reserved for where it names none."""
        if self.reserved_input_tokens is not None:
            return self.reserved_input_tokens
        return self.reserved_bytes

    @property
    def is_halt(self) -> bool:
        return (
            self.cost_micro is not None
            and self.billed_input_tokens > self.input_bound
            and not self.cleared
        )


@dataclass
class Ledger:
    """Every line of the ledger, added up."""

    opening_micro: int = 0
    attempts: dict[str, Attempt] = field(default_factory=dict)

    @property
    def total_micro(self) -> int:
        """What is spent and reserved."""
        return self.opening_micro + sum(
            attempt.counts_micro for attempt in self.attempts.values()
        )

    def halts(self) -> list[Attempt]:
        return [attempt for attempt in self.attempts.values() if attempt.is_halt]

    def open_attempts(self) -> list[Attempt]:
        return [attempt for attempt in self.attempts.values() if attempt.is_open]

    def of_run(self, run_id: str) -> list[Attempt]:
        """The attempts made for one run of the eval."""
        return [
            attempt
            for attempt in self.attempts.values()
            if attempt.purpose.get("run") == run_id
        ]


def _whole(entry: Mapping[str, Any], name: str) -> int:
    value = entry[name]
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} is not a count")
    return value


def _text(entry: Mapping[str, Any], name: str) -> str:
    value = entry[name]
    if not isinstance(value, str) or value == "":
        raise ValueError(f"{name} is not text")
    return value


def _apply(ledger: Ledger, entry: Any) -> None:
    """Add one parsed line to the ledger. Raises for a line that is not one
    of the five kinds, or does not follow from the lines before it."""
    if not isinstance(entry, dict):
        raise TypeError("not an object")
    kind = entry.get("type")
    if kind == "opening":
        ledger.opening_micro += _whole(entry, "already_spent_microusd")
        return
    attempt_id = _text(entry, "attempt")
    if kind == "reserved":
        if attempt_id in ledger.attempts:
            raise ValueError("the attempt is reserved twice")
        purpose = entry["for"]
        if not isinstance(purpose, dict) or not all(
            isinstance(key, str) and isinstance(value, str)
            for key, value in purpose.items()
        ):
            raise ValueError("for is not what the call is for")
        at = datetime.datetime.fromisoformat(_text(entry, "at"))
        if at.tzinfo is None:
            raise ValueError("at has no time zone")
        ledger.attempts[attempt_id] = Attempt(
            id=attempt_id,
            amount_micro=_whole(entry, "amount_microusd"),
            at=at,
            model=_text(entry, "model"),
            body_bytes=_whole(entry, "bytes"),
            purpose=purpose,
            # Only the line of a request with a picture holds the name.
            reserved_input_tokens=(
                _whole(entry, "reserved_input_tokens")
                if "reserved_input_tokens" in entry
                else None
            ),
        )
        return
    attempt = ledger.attempts.get(attempt_id)
    if attempt is None:
        raise ValueError("the attempt was never reserved")
    if kind == "settled":
        if not attempt.is_open:
            raise ValueError("the attempt has ended already")
        attempt.input_tokens = _whole(entry, "input_tokens")
        attempt.output_tokens = _whole(entry, "output_tokens")
        attempt.cache_read_tokens = _whole(entry, "cache_read_tokens")
        attempt.cache_write_tokens = _whole(entry, "cache_write_tokens")
        attempt.reserved_bytes = _whole(entry, "reserved_bytes")
        attempt.cost_micro = _whole(entry, "cost_microusd")
    elif kind == "failed":
        if not attempt.is_open:
            raise ValueError("the attempt has ended already")
        attempt.failed = True
    elif kind == "cleared":
        if attempt.cost_micro is None:
            raise ValueError("only a settled attempt can be cleared")
        attempt.cleared = True
    else:
        raise ValueError("not a line of the ledger")


def _reserved_for(reserved_bytes: int, reserved_input: int | None) -> str:
    """What a halt says an attempt was reserved for: its bytes, or, for a
    request with a picture, the input tokens its line names."""
    if reserved_input is None:
        return f"{reserved_bytes} bytes reserved"
    return f"{reserved_input} input tokens reserved for its text and its pictures"


def read_ledger(path: Path) -> Ledger:
    """The ledger in `path`, read line by line. Raises LedgerDamaged naming
    the first line that does not parse, as after a crash in the middle of a
    write."""
    raw = path.read_bytes()
    lines = raw.split(b"\n")
    # A file of whole lines ends with a line feed, so the last piece is
    # empty. Anything else there is a line that was cut short.
    cut_short = lines.pop() != b""
    ledger = Ledger()
    for number, line in enumerate(lines, start=1):
        try:
            _apply(ledger, json.loads(line))
        except (ValueError, KeyError, TypeError) as exc:
            raise LedgerDamaged(
                f"{path} does not parse at line {number} ({exc}); repair the "
                "file by hand before any further call"
            ) from None
    if cut_short:
        raise LedgerDamaged(
            f"{path} does not parse at line {len(lines) + 1}: the line is cut "
            "short; repair the file by hand before any further call"
        )
    return ledger


# --- The guard -----------------------------------------------------------------


@dataclass(frozen=True)
class SpendFiles:
    """Where the guard keeps its ledger and its lock, and the tracked
    records of runs, one for each agent, that say whether money has ever
    been spent."""

    ledger: Path
    lock: Path
    runs_records: tuple[Path, ...]


def limit_micro_from_environment() -> int:
    """The limit for everything, from HA_MODEL_SPEND_LIMIT_USD, default 60
    dollars."""
    text = os.environ.get(LIMIT_VARIABLE) or DEFAULT_LIMIT_USD
    try:
        return dollars_to_micro(text)
    except ValueError:
        raise SpendError(f"{LIMIT_VARIABLE} is not an amount in dollars") from None


class SpendGuard:
    """One command's hold on the ledger, from its first step to its end.

    A command that will call the model does these in order, each before the
    next: `lock()`; `ready()`; and only then anything else. `reserve()` is
    called with each request as it is about to be sent, and `settle()` or
    `fail()` when it is answered.
    """

    def __init__(
        self,
        files: SpendFiles,
        *,
        limit_micro: int | None = None,
        run_max_micro: int | None = None,
        clock: Clock | None = None,
        prices: dict[str, Price] | None = None,
        image_tokens: dict[str, ImageCeiling] | None = None,
    ) -> None:
        self.files = files
        self.limit_micro = (
            limit_micro_from_environment() if limit_micro is None else limit_micro
        )
        self.run_max_micro = run_max_micro
        # Looked up when the guard is made, so that a test can move the clock.
        self.clock = utc_now if clock is None else clock
        self.prices = prices
        self.image_tokens = image_tokens
        # The attempts this command has reserved, in order.
        self.attempts: list[str] = []
        self._models: dict[str, str] = {}
        self._bytes: dict[str, int] = {}
        # Of the attempts whose request holds a picture: the input tokens
        # reserved for.
        self._input_tokens: dict[str, int] = {}
        self._lock_descriptor: int | None = None

    # The lock

    def lock(self) -> None:
        """Take the exclusive lock, to hold until the command ends. A second
        command in the same checkout does not wait: it is refused."""
        if self._lock_descriptor is not None:
            return
        path = self.files.lock
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(descriptor)
            raise SpendLocked(
                f"another run holds {path}; only one command at a time may "
                "call the model from this checkout"
            ) from None
        self._lock_descriptor = descriptor

    def unlock(self) -> None:
        if self._lock_descriptor is not None:
            fcntl.flock(self._lock_descriptor, fcntl.LOCK_UN)
            os.close(self._lock_descriptor)
            self._lock_descriptor = None

    def __enter__(self) -> Self:
        self.lock()
        return self

    def __exit__(self, *exc: object) -> None:
        self.unlock()

    def _held(self) -> None:
        if self._lock_descriptor is None:
            raise RuntimeError("the spend guard is used without its lock")

    # The ledger

    def ready(self) -> Ledger:
        """Find the ledger readable, or create it: empty, when every
        tracked record is empty too, because then nothing has ever been
        spent. The question is asked of each agent's record, not of one:
        the ledger is for all of them. Raises when it cannot be used, or
        when no call may be made now."""
        self._held()
        path = self.files.ledger
        if not path.exists():
            for record in self.files.runs_records:
                if has_a_line(record):
                    raise LedgerMissing(
                        f"{path} does not exist, and {record} says "
                        "money has been spent that this checkout's ledger does "
                        "not know of; the founder runs manage.py "
                        "start_model_spend_ledger --already-spent-usd <amount> "
                        "with the amount the provider's cost report shows"
                    )
            path.parent.mkdir(parents=True, exist_ok=True)
            os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644))
        return self._usable()

    def _usable(self) -> Ledger:
        """The ledger, when a call may be made now."""
        ledger = read_ledger(self.files.ledger)
        halts = ledger.halts()
        if halts:
            halt = halts[0]
            raise SpendHalted(
                f"attempt {halt.id} was billed {halt.billed_input_tokens} input "
                f"tokens for {_reserved_for(halt.reserved_bytes, halt.reserved_input_tokens)}, so the bound "
                "a reservation rests on does not hold for this model; no call "
                "is made until the founder runs manage.py clear_model_spend_halt "
                f"--attempt {halt.id} --reason <text>"
            )
        now = self.clock()
        for attempt in ledger.open_attempts():
            if now - attempt.at < OPEN_ATTEMPT_WAIT:
                free_at = attempt.at + OPEN_ATTEMPT_WAIT
                raise OpenAttempt(
                    f"attempt {attempt.id}, reserved at {attempt.at.isoformat()}, "
                    "has no recorded end and may still be running at the "
                    f"provider; no call is made before {free_at.isoformat()}"
                )
        return ledger

    def run_micro(self, ledger: Ledger) -> int:
        """What this command's own attempts count as spent."""
        return sum(ledger.attempts[attempt].counts_micro for attempt in self.attempts)

    def reserve(
        self,
        *,
        model: str,
        body_bytes: int,
        max_tokens: int,
        purpose: Mapping[str, str],
        images: int = 0,
        image_bytes: int = 0,
    ) -> str:
        """Reserve the most one attempt can cost, before its request is
        sent, and return the attempt's id. The order is fixed: the amount
        is first added to what is already spent and reserved; if that would
        pass nine tenths of the limit, or the run's own limit, the attempt
        is refused and nothing is written; only otherwise is the `reserved`
        line appended.

        `images` is how many pictures the body holds and `image_bytes` the
        bytes their base64 text takes in it, as the hook counted them in
        the body itself. With none, the body is reserved byte for byte, as
        it always was. With one or more, each picture is reserved at its
        model's ceiling in the place of its bytes; a model with no row in
        the table of pictures is refused before anything is read or
        written."""
        self._held()
        price = price_of(model, self.prices)
        input_tokens: int | None = None
        if images:
            if not 0 <= image_bytes <= body_bytes:
                raise PictureRefused(
                    "the pictures of a request cannot be longer than its body"
                )
            try:
                ceiling = image_tokens_of(model, self.image_tokens)
            except UnknownImageCeiling as exc:
                raise PictureRefused(
                    f"{model} is sent no picture: {exc.reason}"
                ) from None
            input_tokens = reserved_input_tokens(
                body_bytes, images, image_bytes, ceiling
            )
        ledger = self._usable()
        amount = worst_case_micro(
            price, body_bytes if input_tokens is None else input_tokens, max_tokens
        )
        reservable = self.limit_micro * RESERVABLE_TENTHS // 10
        if ledger.total_micro + amount > reservable:
            raise SpendRefused(
                f"an attempt that can cost {micro_to_dollars(amount)} dollars "
                f"would take what is spent and reserved, "
                f"{micro_to_dollars(ledger.total_micro)}, past nine tenths of "
                f"the limit of {micro_to_dollars(self.limit_micro)}"
            )
        if self.run_max_micro is not None:
            run = self.run_micro(ledger)
            if run + amount > self.run_max_micro:
                raise SpendRefused(
                    f"an attempt that can cost {micro_to_dollars(amount)} "
                    f"dollars would take this run, at {micro_to_dollars(run)}, "
                    f"past its limit of {micro_to_dollars(self.run_max_micro)}"
                )
        attempt = uuid.uuid4().hex
        line: dict[str, Any] = {
            "type": "reserved",
            "attempt": attempt,
            "amount_microusd": amount,
            "at": self.clock().isoformat(),
            "model": model,
            "bytes": body_bytes,
            "max_tokens": max_tokens,
            "for": dict(purpose),
        }
        if input_tokens is not None:
            # Only the line of a request with a picture holds these three.
            line["images"] = images
            line["image_bytes"] = image_bytes
            line["reserved_input_tokens"] = input_tokens
        append_line(self.files.ledger, line)
        self.attempts.append(attempt)
        self._models[attempt] = model
        self._bytes[attempt] = body_bytes
        if input_tokens is not None:
            self._input_tokens[attempt] = input_tokens
        return attempt

    def settle(
        self,
        attempt: str,
        *,
        input_tokens: int,
        output_tokens: int,
        cache_read_tokens: int,
        cache_write_tokens: int,
    ) -> None:
        """A reply arrived: record what the tokens the API reported cost.
        The attempt then counts at that cost. When the input tokens billed,
        of all three kinds together, are more than the bytes reserved for,
        the line just written is a halt, and this raises. For a request
        with a picture the bound is the input tokens its reserved line
        names, and `reserved_bytes` stays the body's bytes as they were
        sent, the pictures' text among them."""
        self._held()
        price = price_of(self._models[attempt], self.prices)
        reserved_bytes = self._bytes[attempt]
        append_line(
            self.files.ledger,
            {
                "type": "settled",
                "attempt": attempt,
                "cost_microusd": cost_micro(
                    price,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    cache_read_tokens=cache_read_tokens,
                    cache_write_tokens=cache_write_tokens,
                ),
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "cache_read_tokens": cache_read_tokens,
                "cache_write_tokens": cache_write_tokens,
                "reserved_bytes": reserved_bytes,
                "at": self.clock().isoformat(),
            },
        )
        billed = input_tokens + cache_read_tokens + cache_write_tokens
        reserved_input = self._input_tokens.get(attempt)
        bound = reserved_bytes if reserved_input is None else reserved_input
        if billed > bound:
            raise SpendHalted(
                f"attempt {attempt} was billed {billed} input tokens for "
                f"{_reserved_for(reserved_bytes, reserved_input)}, so the bound a reservation "
                "rests on does not hold for this model; no further call is "
                "made until the founder runs manage.py clear_model_spend_halt "
                f"--attempt {attempt} --reason <text>"
            )

    def fail(self, attempt: str, *, status: int) -> None:
        """The API answered with an error, or with a reply whose usage
        cannot be read: the bill is unknown, so the reservation stays as
        spent."""
        self._held()
        append_line(
            self.files.ledger,
            {
                "type": "failed",
                "attempt": attempt,
                "status": status,
                "at": self.clock().isoformat(),
            },
        )

    # What only the founder runs

    def start_ledger(self, already_spent_micro: int) -> None:
        """Write the ledger with one opening line, for the amount the
        provider's cost report shows. Refused when a ledger exists."""
        self._held()
        path = self.files.ledger
        if path.exists():
            raise SpendError(f"{path} exists already; it is never started again")
        append_line(
            path,
            {
                "type": "opening",
                "already_spent_microusd": already_spent_micro,
                "at": self.clock().isoformat(),
            },
        )

    def clear_halt(self, attempt: str, reason: str) -> None:
        """Append the `cleared` line for an attempt that is a halt."""
        self._held()
        ledger = read_ledger(self.files.ledger)
        found = ledger.attempts.get(attempt)
        if found is None or not found.is_halt:
            raise SpendError(f"attempt {attempt} is not a halt of {self.files.ledger}")
        append_line(
            self.files.ledger,
            {
                "type": "cleared",
                "attempt": attempt,
                "reason": reason,
                "at": self.clock().isoformat(),
            },
        )
