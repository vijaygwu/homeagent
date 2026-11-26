"""The spend guard (A1-17, and the parts of A1-5 that are about money),
tested with a scripted transport behind the real adapter, priced as the
real model is."""

import datetime
from pathlib import Path
from typing import Any

import httpx2
import pytest

from agents import model as model_module
from agents import spend as spend_module
from agents.files import AgentFiles
from agents.invoice import EXPENSE_ACCOUNTS
from agents.model import (
    CURRENT_PROMPT,
    MAX_TOKENS,
    AnthropicInvoiceModel,
    AssociationEntry,
    EmailText,
    ModelNoAnswer,
    ModelRequest,
    ModelRetryable,
    VendorEntry,
)
from agents.models import InvoiceCoding
from agents.prices import PRICES, UnknownPrice
from agents.spend import (
    LedgerDamaged,
    LedgerMissing,
    OpenAttempt,
    SpendError,
    SpendGuard,
    SpendHalted,
    SpendLocked,
    SpendRefused,
    append_line,
    read_ledger,
)
from agents.tests.support import (
    CannedTransport,
    Inbox,
    api_error,
    fixture_case,
    held,
    jsonl,
    manage,
    message,
    write_fixture_world,
)
from agents.tests.test_checks import ASSOCIATION, VENDOR, coded

MODEL = "claude-opus-5-5"
OPUS = PRICES[MODEL]
START = datetime.datetime(2026, 11, 26, 12, 0, tzinfo=datetime.UTC)
ANSWER = coded().model_dump()


class Clock:
    """A clock a test moves by hand."""

    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> datetime.datetime:
        return self.now

    def advance(self, **by: int) -> None:
        self.now += datetime.timedelta(**by)


def request_for(
    body: str = "Bill to: Abbott Townhomes", case: str = "c1"
) -> ModelRequest:
    return ModelRequest(
        prompt=CURRENT_PROMPT,
        accounts=EXPENSE_ACCOUNTS,
        associations=(
            AssociationEntry(ASSOCIATION, "Abbott Townhomes", "townhome", "TX"),
        ),
        vendors=(
            VendorEntry(VENDOR, "Greenway Lawn Care", "landscaping", "gw@example.com"),
        ),
        email=EmailText("gw@example.com", "Invoice 1", "2025-03-10", body),
        purpose={"run": "run-1", "case": case},
    )


def worst(body: bytes) -> int:
    """The most an attempt with that body can cost, in millionths of a
    dollar: every byte at 5 dollars a million, 4,000 tokens at 20."""
    return len(body) * 5 + MAX_TOKENS * 20


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.mark.usefixtures("marker_key")
def test_spend_is_capped(files: AgentFiles, clock: Clock) -> None:
    """protects=the project's own guard stops before its limit, whatever
    fails, and nothing is sent in batches;
    fails_when=an attempt is made that could pass the run's limit or the
    total, a crash or a failed attempt frees its reservation, two runs
    proceed at once, or a batch call exists in the code;
    no_claim=prices are a table in code, which can be out of date; the API's
    own bill is the authority.
    """
    ledger_at_request: list[list[dict[str, Any]]] = []

    def answers(request: httpx2.Request) -> httpx2.Response:
        # What the ledger holds when the request reaches the API.
        ledger_at_request.append(jsonl(files.spend_ledger))
        return message(ANSWER)

    transport = CannedTransport(answers)
    guard = held(files, clock)
    assert files.spend_ledger.read_bytes() == b""
    model = AnthropicInvoiceModel(MODEL, guard, transport)

    # A `reserved` line with its time is written before the attempt: the
    # reservation is exactly the number of bytes of the body as sent at the
    # cache-write rate plus max_tokens at the output rate.
    reply = model.answer(request_for())
    assert reply.answer is not None
    body = transport.bodies[0]
    (reserved,) = ledger_at_request[0]
    assert reserved == {
        "type": "reserved",
        "attempt": reserved["attempt"],
        "amount_microusd": worst(body),
        "at": START.isoformat(),
        "model": MODEL,
        "bytes": len(body),
        "max_tokens": 4_000,
        "for": {"run": "run-1", "case": "c1"},
    }
    assert reserved["amount_microusd"] == len(body) * 5 + 80_000
    assert len(body) > 3_000
    # A reply adds a `settled` line, and the attempt then counts at the
    # cost of the tokens the API reported.
    cost = 120 * 4 + 80 * 20 + (900 * 200_000 + 999_999) // 1_000_000
    assert jsonl(files.spend_ledger)[1] == {
        "type": "settled",
        "attempt": reserved["attempt"],
        "cost_microusd": cost,
        "input_tokens": 120,
        "output_tokens": 80,
        "cache_read_tokens": 900,
        "cache_write_tokens": 0,
        "reserved_bytes": len(body),
        "at": START.isoformat(),
    }
    assert read_ledger(files.spend_ledger).total_micro == cost == 2_260

    # An attempt whose worst case would take what is spent and reserved
    # past nine tenths of the limit is refused before it is made, and
    # leaves no line. One millionth below, it is made.
    lines = files.spend_ledger.read_bytes()
    amount = worst(body)
    exact = (cost + amount) * 10 // 9 + 1
    assert exact * 9 // 10 == cost + amount
    for limit in (exact - 2, amount, 0):
        guard = _swap(guard, files, clock, limit_micro=limit)
        with pytest.raises(SpendRefused, match="past nine tenths of the limit"):
            AnthropicInvoiceModel(MODEL, guard, transport).answer(request_for())
        assert files.spend_ledger.read_bytes() == lines
        assert len(transport.requests) == 1
    # The run's own limit, on top of the limit for everything.
    guard = _swap(guard, files, clock, run_max_micro=amount - 1)
    with pytest.raises(SpendRefused, match="past its limit"):
        AnthropicInvoiceModel(MODEL, guard, transport).answer(request_for())
    assert files.spend_ledger.read_bytes() == lines
    assert len(transport.requests) == 1
    # At exactly nine tenths of the limit the attempt is made.
    guard = _swap(guard, files, clock, limit_micro=exact)
    AnthropicInvoiceModel(MODEL, guard, transport).answer(request_for())
    assert len(transport.requests) == 2
    assert read_ledger(files.spend_ledger).total_micro == 2 * cost
    # A run whose own limit is one attempt's worst case makes one attempt.
    # It has then spent that attempt's cost, and a second attempt would
    # take it past its own limit.
    guard = _swap(guard, files, clock, run_max_micro=amount)
    AnthropicInvoiceModel(MODEL, guard, transport).answer(request_for())
    assert len(transport.requests) == 3
    with pytest.raises(SpendRefused, match="past its limit"):
        AnthropicInvoiceModel(MODEL, guard, transport).answer(request_for())
    assert len(transport.requests) == 3
    assert read_ledger(files.spend_ledger).total_micro == 3 * cost

    # A second command started while the first holds the lock is refused
    # without calling anything.
    with pytest.raises(SpendLocked, match="another run holds"):
        SpendGuard(files.spend, clock=clock).lock()
    guard.unlock()
    again = SpendGuard(files.spend, clock=clock)
    again.lock()
    again.unlock()

    # A model with no row in the price table cannot be called.
    guard = held(files, clock)
    with pytest.raises(UnknownPrice):
        guard.reserve(
            model="claude-unpriced-1", body_bytes=10, max_tokens=10, purpose={}
        )


def _swap(
    guard: SpendGuard, files: AgentFiles, clock: Clock, **options: Any
) -> SpendGuard:
    """Let go of one guard and take the lock with another: the next
    command."""
    guard.unlock()
    return held(files, clock, **options)


@pytest.mark.usefixtures("marker_key")
def test_a_reservation_is_the_bytes_as_sent(files: AgentFiles, clock: Clock) -> None:
    """Two requests that differ only in an email body of the same number of
    characters, one in plain letters and one in four-byte characters,
    differ in their reservations by exactly the difference of their byte
    counts at the cache-write rate."""
    transport = CannedTransport(message(ANSWER))
    model = AnthropicInvoiceModel(MODEL, held(files, clock), transport)
    plain, wide = "x" * 400, "\U0001f600" * 400
    model.answer(request_for(plain))
    model.answer(request_for(wide))
    first, second = (
        line for line in jsonl(files.spend_ledger) if line["type"] == "reserved"
    )
    assert (first["bytes"], second["bytes"]) == tuple(
        len(body) for body in transport.bodies
    )
    # The four-byte characters go out as themselves: three bytes more each.
    assert second["bytes"] - first["bytes"] == 400 * 3
    assert wide.encode() in transport.bodies[1]
    assert (
        second["amount_microusd"] - first["amount_microusd"]
        == (second["bytes"] - first["bytes"]) * 5
        == 6_000
    )
    assert (
        OPUS.cache_write
        == 5_000_000
        == max(OPUS.input, OPUS.cache_read, OPUS.cache_write)
    )


@pytest.mark.usefixtures("marker_key")
def test_a_failed_or_unfinished_attempt_keeps_its_reservation(
    files: AgentFiles, clock: Clock
) -> None:
    """Three attempts answered by server errors leave three `failed` lines
    and three reservations as spent. A timeout leaves the attempt open and
    is not tried again; so does a process killed after its request was sent
    and before any answer. In both cases a new process started within 15
    minutes of the reservation makes no call, and one started later does;
    the attempt then counts at its reserved amount for good."""

    class Killed(BaseException):
        """The process is killed with a request out."""

    transport = CannedTransport(
        api_error(500, "api_error"),
        api_error(529, "overloaded_error"),
        api_error(429, "rate_limit_error", {"retry-after": "7"}),
        httpx2.ReadTimeout("the read timed out"),
        Killed(),
        message(ANSWER),
    )
    guard = held(files, clock)
    model = AnthropicInvoiceModel(MODEL, guard, transport)
    waits = []
    for _ in range(3):
        with pytest.raises(ModelRetryable) as failed:
            model.answer(request_for())
        waits.append(failed.value.retry_after)
    assert waits == [None, None, 7.0]
    amount = worst(transport.bodies[0])
    ledger = jsonl(files.spend_ledger)
    assert [line["type"] for line in ledger] == ["reserved", "failed"] * 3
    assert [line["status"] for line in ledger[1::2]] == [500, 529, 429]
    assert read_ledger(files.spend_ledger).total_micro == 3 * amount

    # A timeout: the attempt stays open, with one reservation and no second
    # attempt.
    with pytest.raises(ModelNoAnswer, match="may still be running"):
        model.answer(request_for())
    assert len(transport.requests) == 4
    ledger = jsonl(files.spend_ledger)
    assert [line["type"] for line in ledger[6:]] == ["reserved"]
    open_attempt = ledger[6]["attempt"]
    # No further call in this process, and none in the next one.
    with pytest.raises(OpenAttempt, match=open_attempt):
        model.answer(request_for())
    guard.unlock()
    clock.advance(minutes=14, seconds=59)
    with pytest.raises(OpenAttempt, match=f"attempt {open_attempt}"):
        held(files, clock)
    assert len(transport.requests) == 4
    assert files.spend_ledger.read_text().count("\n") == 7
    # Fifteen minutes after the reservation it runs, and the attempt still
    # counts at what was reserved for it.
    clock.advance(seconds=1)
    guard = held(files, clock)
    model = AnthropicInvoiceModel(MODEL, guard, transport)
    assert read_ledger(files.spend_ledger).total_micro == 4 * amount

    # The process is killed after its request was sent.
    with pytest.raises(Killed):
        model.answer(request_for())
    assert len(transport.requests) == 5
    guard.unlock()
    killed = jsonl(files.spend_ledger)[-1]
    assert (killed["type"], killed["at"]) == ("reserved", clock.now.isoformat())
    clock.advance(minutes=10)
    with pytest.raises(OpenAttempt, match=killed["attempt"]):
        held(files, clock)
    clock.advance(minutes=5)
    guard = held(files, clock)
    AnthropicInvoiceModel(MODEL, guard, transport).answer(request_for())
    assert len(transport.requests) == 6
    total = read_ledger(files.spend_ledger).total_micro
    assert total == 5 * amount + 2_260
    guard.unlock()


@pytest.mark.usefixtures("marker_key")
def test_a_bill_above_the_reservation_halts_every_call(
    files: AgentFiles, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A reply that bills more input tokens, of all three kinds together,
    than the bytes reserved for stops every further call: in this process,
    and in a new one, including one started after a crash straight after
    that line was written, until `clear_model_spend_halt` has been run for
    that attempt."""
    transport = CannedTransport(message(ANSWER))
    guard = held(files, clock)
    model = AnthropicInvoiceModel(MODEL, guard, transport)
    model.answer(request_for())
    size = len(transport.bodies[0])
    # One token more than the bytes reserved for, spread over the three
    # kinds of input token.
    over = {
        "input_tokens": 100,
        "output_tokens": 50,
        "cache_read_input_tokens": size - 150,
        "cache_creation_input_tokens": 51,
    }
    at_the_bound = {**over, "cache_creation_input_tokens": 50}
    transport.replies = [
        message(ANSWER, usage=at_the_bound),
        message(ANSWER, usage=over),
    ]
    model.answer(request_for())
    with pytest.raises(SpendHalted, match="was billed") as halted:
        model.answer(request_for())
    assert len(transport.requests) == 3
    settled = jsonl(files.spend_ledger)[-1]
    assert settled["type"] == "settled"
    assert settled["attempt"] in halted.value.reason
    assert (
        settled["input_tokens"]
        + settled["cache_read_tokens"]
        + settled["cache_write_tokens"],
        settled["reserved_bytes"],
    ) == (size + 1, size)
    lines = files.spend_ledger.read_bytes()

    # No further call: here, and in a process started afterwards.
    transport.replies = [message(ANSWER)]
    with pytest.raises(SpendHalted, match=settled["attempt"]):
        model.answer(request_for())
    guard.unlock()
    with pytest.raises(SpendHalted, match="clear_model_spend_halt --attempt"):
        held(files, clock)
    assert len(transport.requests) == 3
    assert files.spend_ledger.read_bytes() == lines

    # Only an attempt that is a halt can be cleared, and only with a reason.
    monkeypatch.setattr(spend_module, "utc_now", clock)
    first = jsonl(files.spend_ledger)[0]["attempt"]
    for attempt, reason in ((first, "checked"), ("no-such-attempt", "checked")):
        ran = manage("clear_model_spend_halt", "--attempt", attempt, "--reason", reason)
        assert ran.exit_code == 1 and "is not a halt" in ran.output
    ran = manage(
        "clear_model_spend_halt", "--attempt", settled["attempt"], "--reason", "  "
    )
    assert ran.exit_code == 1
    assert files.spend_ledger.read_bytes() == lines
    ran = manage(
        "clear_model_spend_halt",
        "--attempt",
        settled["attempt"],
        "--reason",
        "the provider counted the schema twice; checked with the cost report",
    )
    assert ran.exit_code == 0, ran.output
    assert jsonl(files.spend_ledger)[-1] == {
        "type": "cleared",
        "attempt": settled["attempt"],
        "reason": "the provider counted the schema twice; checked with the cost report",
        "at": clock.now.isoformat(),
    }
    guard = held(files, clock)
    AnthropicInvoiceModel(MODEL, guard, transport).answer(request_for())
    assert len(transport.requests) == 4
    guard.unlock()


def test_a_damaged_ledger_stops_every_call(files: AgentFiles, clock: Clock) -> None:
    """A ledger whose last line is cut short, as by a crash while a
    reservation or a settlement was being written, makes the guard refuse
    every call until the file is repaired. So does any line that does not
    parse or does not follow from the lines before it. The guard never
    starts again from zero."""
    guard = held(files, clock)
    attempt = guard.reserve(model=MODEL, body_bytes=1_000, max_tokens=4_000, purpose={})
    guard.settle(
        attempt,
        input_tokens=10,
        output_tokens=5,
        cache_read_tokens=0,
        cache_write_tokens=0,
    )
    whole = files.spend_ledger.read_bytes()
    reserved_line, settled_line = whole.splitlines(keepends=True)
    guard.unlock()
    damaged = [
        (whole[:-20], 2, "cut short"),
        (reserved_line + settled_line[:-1], 2, "cut short"),
        (reserved_line[:30], 1, "cut short"),
        (whole + b"{}\n", 3, "attempt"),
        (b"not json\n" + whole, 1, "does not parse"),
        (settled_line + reserved_line, 1, "never reserved"),
        (whole + settled_line, 3, "ended already"),
        (reserved_line + reserved_line, 2, "reserved twice"),
        (
            whole.replace(b'"amount_microusd":85000', b'"amount_microusd":-1'),
            1,
            "not a count",
        ),
        (whole.replace(b'"type":"settled"', b'"type":"refunded"'), 2, "not a line"),
        (b"[1]\n", 1, "not an object"),
    ]
    assert b'"amount_microusd":85000' in whole
    for content, line, why in damaged:
        files.spend_ledger.write_bytes(content)
        with pytest.raises(LedgerDamaged, match=f"at line {line}") as refused:
            held(files, clock)
        assert why in refused.value.reason, (content, refused.value.reason)
        assert "repair the file by hand" in refused.value.reason
        # Nothing was written.
        assert files.spend_ledger.read_bytes() == content
    # Repaired, it is taken again, and still counts what it counted.
    files.spend_ledger.write_bytes(whole)
    guard = held(files, clock)
    assert read_ledger(files.spend_ledger).total_micro == 10 * 4 + 5 * 20
    guard.unlock()
    # A guard that does not hold the lock reserves nothing.
    with pytest.raises(RuntimeError, match="without its lock"):
        guard.reserve(model=MODEL, body_bytes=1, max_tokens=1, purpose={})


def test_a_missing_ledger_is_not_taken_for_nothing_spent(
    files: AgentFiles, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A missing ledger is created when the tracked run record is empty, so
    that a first run in a fresh checkout goes ahead, and is refused when
    that record holds a line of any kind, a `tuning` line among them, until
    `start_model_spend_ledger` has been run."""
    monkeypatch.setattr(spend_module, "utc_now", clock)
    assert not files.spend_ledger.exists() and not files.runs_record.exists()
    guard = held(files, clock)
    assert files.spend_ledger.read_bytes() == b""
    guard.unlock()

    # The record holds a line, and the ledger is gone.
    files.spend_ledger.unlink()
    append_line(
        files.runs_record,
        {
            "kind": "tuning",
            "at": START.isoformat(),
            "model": MODEL,
            "prompt_version": "v1",
        },
    )
    with pytest.raises(LedgerMissing, match="start_model_spend_ledger"):
        held(files, clock)
    assert not files.spend_ledger.exists()
    # A record that holds only blank space says nothing was spent.
    record = files.runs_record.read_bytes()
    files.runs_record.write_bytes(b"\n  \n")
    held(files, clock).unlock()
    files.spend_ledger.unlink()
    files.runs_record.write_bytes(record)

    # The founder states what the provider's cost report shows.
    for amount in ("ten", "-1", "0.0000001"):
        ran = manage("start_model_spend_ledger", "--already-spent-usd", amount)
        assert ran.exit_code == 1 and not files.spend_ledger.exists()
    ran = manage("start_model_spend_ledger", "--already-spent-usd", "12.50")
    assert ran.exit_code == 0, ran.output
    assert jsonl(files.spend_ledger) == [
        {
            "type": "opening",
            "already_spent_microusd": 12_500_000,
            "at": clock.now.isoformat(),
        }
    ]
    # It is never started again.
    ran = manage("start_model_spend_ledger", "--already-spent-usd", "0")
    assert ran.exit_code == 1 and "exists already" in ran.output
    # What was already spent counts against the limit: 12.50 and an attempt
    # of 15 dollars pass nine tenths of 30.
    guard = held(files, clock)
    assert read_ledger(files.spend_ledger).total_micro == 12_500_000
    with pytest.raises(SpendRefused):
        guard.reserve(model=MODEL, body_bytes=3_000_000, max_tokens=0, purpose={})
    guard.reserve(model=MODEL, body_bytes=2_900_000, max_tokens=0, purpose={})
    guard.unlock()


def test_the_limit_comes_from_the_environment(
    files: AgentFiles, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The limit for everything is HA_MODEL_SPEND_LIMIT_USD, 30 dollars when
    it is not set, and the last tenth of it is never reserved against."""
    assert SpendGuard(files.spend).limit_micro == 30_000_000
    monkeypatch.setenv("HA_MODEL_SPEND_LIMIT_USD", "")
    assert SpendGuard(files.spend).limit_micro == 30_000_000
    monkeypatch.setenv("HA_MODEL_SPEND_LIMIT_USD", "12.5")
    assert SpendGuard(files.spend).limit_micro == 12_500_000
    monkeypatch.setenv("HA_MODEL_SPEND_LIMIT_USD", "plenty")
    with pytest.raises(SpendError, match="is not an amount in dollars"):
        SpendGuard(files.spend)
    monkeypatch.setenv("HA_MODEL_SPEND_LIMIT_USD", "1")
    guard = held(files)
    # Nine tenths of a dollar: 900,000 millionths, at 5 a byte. The attempt
    # fails, so its reservation stays as spent.
    attempt = guard.reserve(model=MODEL, body_bytes=180_000, max_tokens=0, purpose={})
    guard.fail(attempt, status=500)
    with pytest.raises(SpendRefused):
        guard.reserve(model=MODEL, body_bytes=1, max_tokens=0, purpose={})
    guard.unlock()


@pytest.mark.usefixtures("marker_key")
def test_only_one_call_to_the_messages_api_gets_out(
    files: AgentFiles, clock: Clock
) -> None:
    """The hooks let nothing out but a POST to /v1/messages that names its
    model and its max_tokens, and settle nothing they did not reserve."""
    hooks = model_module._GuardHooks(held(files, clock))
    refused = [
        httpx2.Request(
            "POST", "https://api.anthropic.com/v1/messages/batches", json={}
        ),
        httpx2.Request("GET", "https://api.anthropic.com/v1/messages"),
        httpx2.Request("POST", "https://api.anthropic.com/v1/messages", content=b"{"),
        httpx2.Request(
            "POST", "https://api.anthropic.com/v1/messages", json={"model": MODEL}
        ),
        httpx2.Request(
            "POST",
            "https://api.anthropic.com/v1/messages",
            json={"model": MODEL, "max_tokens": "many"},
        ),
        # Another path, with a body the Messages API would take.
        httpx2.Request(
            "POST",
            "https://api.anthropic.com/v1/messages/batches",
            json={"model": MODEL, "max_tokens": 16},
        ),
        httpx2.Request(
            "POST",
            "https://api.anthropic.com/v1/messages/count_tokens",
            json={"model": MODEL, "max_tokens": 16},
        ),
        httpx2.Request(
            "POST",
            "https://api.anthropic.com/v1/complete",
            json={"model": MODEL, "max_tokens": 16},
        ),
    ]
    for request in refused:
        with pytest.raises(SpendError):
            hooks.before_request(request)
    assert files.spend_ledger.read_bytes() == b""
    with pytest.raises(SpendError, match="was not reserved"):
        hooks.after_response(message(ANSWER))


# --- Through the commands (A1-5, A1-17) ----------------------------------------


@pytest.mark.django_db
@pytest.mark.usefixtures("marker_key")
def test_a_timed_out_call_stops_the_command_and_the_next_one(
    inbox: Inbox, files: AgentFiles, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An email whose model call timed out has no coding and one
    reservation, no second attempt is made, and the run stops with exit 1.
    A new command started straight afterwards makes no call and exits 1
    naming the open attempt; started with the clock 15 minutes later, it
    runs. Before its first request a command with a real model appends an
    `inbox` line to the record."""
    monkeypatch.setattr(spend_module, "utc_now", clock)
    first, second = inbox.take_in(), inbox.take_in()
    answer = inbox.coded().model_dump()
    record_at_request: list[int] = []

    def answers(request: httpx2.Request) -> httpx2.Response:
        record_at_request.append(len(jsonl(files.runs_record)))
        return message(answer)

    transport = CannedTransport(httpx2.ReadTimeout("the read timed out"), answers)
    monkeypatch.setattr(model_module, "testing_transport", transport)
    command = (
        "code_invoice_emails",
        "--company",
        str(inbox.company_id),
        "--model",
        MODEL,
    )

    ran = manage(*command)
    assert ran.exit_code == 1
    assert "timed out with no answer" in ran.output
    assert len(transport.requests) == 1
    assert not InvoiceCoding.objects.filter(email_id__in=[first, second]).exists()
    ledger = jsonl(files.spend_ledger)
    assert [line["type"] for line in ledger] == ["reserved"]
    assert ledger[0]["for"] == {"email": str(first)}
    assert [line["kind"] for line in jsonl(files.runs_record)] == ["inbox"]

    # Straight afterwards: no call, exit 1, the open attempt named, and no
    # second line in the record.
    clock.advance(minutes=14)
    ran = manage(*command)
    assert ran.exit_code == 1
    assert f"attempt {ledger[0]['attempt']}" in ran.output
    assert len(transport.requests) == 1
    assert len(jsonl(files.runs_record)) == 1
    assert len(jsonl(files.spend_ledger)) == 1

    # Fifteen minutes after the reservation, it runs.
    clock.advance(minutes=1)
    ran = manage(*command)
    assert ran.exit_code == 0, ran.output
    assert len(transport.requests) == 3
    assert record_at_request == [2, 2]
    assert InvoiceCoding.objects.filter(email_id__in=[first, second]).count() == 2
    assert "2 emails: 2 proposed, 0 need a person, 0 left uncoded" in ran.output
    assert [line["kind"] for line in jsonl(files.runs_record)] == ["inbox", "inbox"]
    assert jsonl(files.runs_record)[0] == {
        "kind": "inbox",
        "at": START.isoformat(),
        "model": MODEL,
        "prompt_version": CURRENT_PROMPT.version,
    }
    # With nothing left to code, the command calls nothing and writes no
    # line; and the stand-in needs no guard at all.
    ran = manage(*command)
    assert (ran.exit_code, ran.output.strip()) == (0, "no email to code")
    assert len(jsonl(files.runs_record)) == 2


@pytest.mark.django_db
@pytest.mark.usefixtures("marker_key")
def test_a_second_command_does_not_wait_for_the_lock(
    inbox: Inbox, files: AgentFiles, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A second command started while the first holds the lock exits 1
    without calling anything, and marks nothing: not a set, and not the
    record."""
    inbox.take_in()
    transport = CannedTransport(message(inbox.coded().model_dump()))
    monkeypatch.setattr(model_module, "testing_transport", transport)
    cases = [fixture_case(inbox, "test", n) for n in range(1, 3)]
    world = write_fixture_world(tmp_path / "world", inbox, cases)
    first = SpendGuard(files.spend)
    first.lock()
    commands = [
        ("code_invoice_emails", "--company", str(inbox.company_id), "--model", MODEL),
        (
            "eval_invoice_agent",
            "--dir",
            str(world.folder),
            "--golden",
            str(world.golden),
            "--set",
            "test",
            "--max-usd",
            "5",
            "--model",
            MODEL,
        ),
        ("start_model_spend_ledger", "--already-spent-usd", "1"),
        ("clear_model_spend_halt", "--attempt", "a", "--reason", "r"),
    ]
    for command in commands:
        ran = manage(*command)
        assert ran.exit_code == 1, command
        assert "another run holds" in ran.output, command
    assert transport.requests == []
    assert not files.runs_record.exists()
    assert not files.spend_ledger.exists()
    assert not files.eval_runs.exists()
    first.unlock()


@pytest.mark.django_db
def test_a_ledger_that_cannot_be_used_is_what_a_command_reports_first(
    inbox: Inbox, files: AgentFiles
) -> None:
    """A command with a real model looks at the ledger before it builds the
    model: with a damaged ledger and nothing that would let the model be
    built, it is the ledger it reports, and the record gets no line."""
    inbox.take_in()
    files.spend_ledger.parent.mkdir(parents=True, exist_ok=True)
    files.spend_ledger.write_bytes(b"not json\n")
    ran = manage(
        "code_invoice_emails", "--company", str(inbox.company_id), "--model", MODEL
    )
    assert ran.exit_code == 1
    assert "does not parse at line 1" in ran.output
    assert "transport" not in ran.output and "ANTHROPIC_API_KEY" not in ran.output
    assert not files.runs_record.exists()
    assert files.spend_ledger.read_bytes() == b"not json\n"
