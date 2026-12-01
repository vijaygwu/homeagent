"""The spend guard and a request that holds a picture (criteria 4 and 23
of docs/specs/m4-7-2-photograph-reading.md): what is reserved, what a halt
compares, what the hook refuses, and what a trace keeps of a picture.

Every request here goes to a transport that answers stated token counts,
behind the real class the agents' models are; nothing is sent. The model
of these tests is that class with one method that hands `_parse` a user
message of blocks, as the inspection agent's model does.
"""

import base64
import datetime
import hashlib
import json
from typing import Any

import pytest
from pydantic import BaseModel

from agents import model as model_module
from agents import prices as prices_module
from agents.files import AgentFiles
from agents.model import (
    MAX_TEXT_BYTES,
    MAX_TOKENS,
    AnthropicStructuredModel,
    ModelRejected,
    Parsed,
    UserContent,
    image_block,
    marked_blocks,
    pictures_of,
    text_block,
)
from agents.prices import (
    IMAGE_TOKENS,
    PRICES,
    ImageCeiling,
    UnknownImageCeiling,
    image_tokens_of,
    reserved_input_tokens,
)
from agents.spend import (
    PictureRefused,
    SpendGuard,
    SpendHalted,
    append_line,
    read_ledger,
)
from agents.tests.support import CannedTransport, api_error, held, jsonl, message
from agents.tests.tracing_support import StandInTracer
from agents.tracing import Call, TracedAgent, event_of, kept_user

Json = dict[str, Any]

MODEL = "claude-opus-5-5"
CEILING = 4_784
PURPOSE = {"run": "run-1", "case": "dev-007"}
START = datetime.datetime(2026, 12, 1, 12, 0, tzinfo=datetime.UTC)


class Seen(BaseModel):
    seen: str


ANSWER = {"seen": "a home"}


def picture(size: int = 900) -> bytes:
    """Bytes that begin as a PNG does. No transport reads them."""
    return (b"\x89PNG\r\n\x1a\n" + bytes(range(256)) * (size // 256 + 1))[:size]


class PictureModel(AnthropicStructuredModel):
    """The class every agent's model is, asked with a user message that is
    handed in whole."""

    def ask(self, user: UserContent, text: str = "Rules.") -> Parsed:
        return self._parse(
            purpose=PURPOSE,
            max_tokens=MAX_TOKENS,
            system=marked_blocks(["Instructions.", text]),
            user=user,
            effort="medium",
            output_format=Seen,
            traced=lambda: TracedAgent("picture-test", "v0", "0" * 64),
        )


def blocks(size: int = 900, day: str = "Walked on 2025-03-10.") -> UserContent:
    return [image_block("image/png", picture(size)), text_block(day)]


def usage(input_tokens: int, cache_read: int = 0, cache_write: int = 0) -> Json:
    return {
        "input_tokens": input_tokens,
        "output_tokens": 40,
        "cache_read_input_tokens": cache_read,
        "cache_creation_input_tokens": cache_write,
    }


def data_of(body: bytes) -> str:
    """The base64 text of the one picture a body holds."""
    content = json.loads(body)["messages"][0]["content"]
    (image,) = [block for block in content if block["type"] == "image"]
    data: str = image["source"]["data"]
    return data


# --- What is reserved ---------------------------------------------------------------


@pytest.mark.usefixtures("marker_key")
def test_a_call_with_a_picture_is_reserved_for_its_text_and_one_ceiling(
    files: AgentFiles,
) -> None:
    """protects=a picture is reserved by what it can cost and not by its
    bytes, once and not twice, worked out by the hook from the body it is
    handed;
    fails_when=the picture's base64 text is reserved as bytes, the ceiling
    is left out or counted twice, or the reserved line lacks one of its
    three names;
    no_claim=the ceiling is the table's; what the provider bills a picture
    is not shown.
    """
    assert IMAGE_TOKENS[MODEL].tokens == CEILING
    transport = CannedTransport(message(ANSWER, usage=usage(700)))
    guard = held(files)
    model = PictureModel(MODEL, guard, transport)
    parsed = model.ask(blocks())
    assert parsed.output == Seen(seen="a home")

    (body,) = transport.bodies
    data = data_of(body)
    # The picture travels as it was handed in, byte for byte.
    assert base64.b64decode(data) == picture()
    text_bytes = len(body) - len(data)
    reserved, settled = jsonl(files.spend_ledger)
    assert reserved["type"] == "reserved"
    assert reserved["bytes"] == len(body)
    assert reserved["images"] == 1
    assert reserved["image_bytes"] == len(data)
    assert reserved["reserved_input_tokens"] == text_bytes + CEILING
    # Five dollars a million tokens for the text's bytes and the ceiling,
    # twenty for the reply: millionths of a dollar.
    assert reserved["amount_microusd"] == (text_bytes + CEILING) * 5 + MAX_TOKENS * 20
    assert reserved["for"] == PURPOSE
    # `reserved_bytes` stays the body's bytes as they were sent.
    assert settled["type"] == "settled"
    assert settled["reserved_bytes"] == len(body)

    # Two pictures: two ceilings, and both texts out of the bytes.
    transport = CannedTransport(message(ANSWER, usage=usage(700)))
    model = PictureModel(MODEL, guard, transport)
    both: UserContent = [
        image_block("image/png", picture(900)),
        image_block("image/png", picture(1_500)),
        text_block("Walked on 2025-03-10."),
    ]
    model.ask(both)
    (body,) = transport.bodies
    images = [
        block["source"]["data"]
        for block in json.loads(body)["messages"][0]["content"]
        if block["type"] == "image"
    ]
    assert len(images) == 2
    line = jsonl(files.spend_ledger)[2]
    assert line["images"] == 2
    assert line["image_bytes"] == sum(map(len, images))
    text_bytes = len(body) - sum(map(len, images))
    assert line["reserved_input_tokens"] == text_bytes + 2 * CEILING
    assert reserved_input_tokens(1_000, 2, 300, 50) == 800


@pytest.mark.usefixtures("marker_key")
def test_a_body_with_no_image_block_is_reserved_to_the_byte_as_before(
    files: AgentFiles,
) -> None:
    """protects=a request without a picture is reserved, written and
    judged as it always was;
    fails_when=its reserved line gains a name, or its amount is not its
    bytes at the cache-write rate and `max_tokens` at the output rate;
    no_claim=the three earlier agents' bodies are held by
    test_bodies_as_they_were.py.
    """
    transport = CannedTransport(message(ANSWER, usage=usage(120)))
    model = PictureModel(MODEL, held(files), transport)
    # One text, and then blocks that hold a text alone.
    model.ask("A day.")
    model.ask([text_block("A day.")])
    for body, reserved in zip(
        transport.bodies, jsonl(files.spend_ledger)[::2], strict=True
    ):
        assert sorted(reserved) == [
            "amount_microusd",
            "at",
            "attempt",
            "bytes",
            "for",
            "max_tokens",
            "model",
            "type",
        ]
        assert reserved["bytes"] == len(body)
        assert reserved["amount_microusd"] == len(body) * 5 + MAX_TOKENS * 20
    assert pictures_of(json.loads(transport.bodies[0])) == (0, 0)
    assert pictures_of(json.loads(transport.bodies[1])) == (0, 0)


@pytest.mark.usefixtures("marker_key")
def test_a_model_with_no_row_is_sent_no_picture(files: AgentFiles) -> None:
    """protects=a model whose picture's cost nobody read is sent none;
    fails_when=anything is reserved or sent for it, or a picture is
    reserved by its bytes;
    no_claim=the table's one row is the founder's session's reading.
    """
    assert sorted(IMAGE_TOKENS) == [MODEL]
    assert sorted(PRICES) == [MODEL]
    transport = CannedTransport(message(ANSWER, usage=usage(120)))
    guard = held(files, image_tokens={})
    model = PictureModel(MODEL, guard, transport)
    with pytest.raises(PictureRefused, match="is sent no picture"):
        model.ask(blocks())
    assert transport.requests == []
    assert files.spend_ledger.read_bytes() == b""
    # A text of the same model is still sent.
    model.ask("A day.")
    assert len(transport.requests) == 1

    # A row needs a count above zero, an address and a day.
    day = datetime.date(2026, 11, 30)
    with pytest.raises(UnknownImageCeiling, match="no row"):
        image_tokens_of("another-model")
    for row in (
        ImageCeiling(0, "https://example.invalid/vision", day),
        ImageCeiling(100, "", day),
        ImageCeiling(100, "https://example.invalid/vision", None),  # type: ignore[arg-type]
    ):
        with pytest.raises(UnknownImageCeiling):
            image_tokens_of(MODEL, {MODEL: row})
    assert image_tokens_of(MODEL) == CEILING
    row = IMAGE_TOKENS[MODEL]
    assert row.read_at.startswith("https://platform.claude.com/docs/")
    assert row.as_of == day


# --- What a halt compares -----------------------------------------------------------


@pytest.mark.usefixtures("marker_key")
def test_a_bill_above_the_reserved_input_tokens_halts_and_one_below_does_not(
    files: AgentFiles, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=a call with a picture is judged by the input tokens its
    own reserved line names, in the place of its bytes;
    fails_when=a small picture billed above its bytes is a halt, a large
    picture billed above its text and its ceiling is none, or the table is
    read again for a line that is settled;
    no_claim=that a picture's tokens are inside the input tokens a reply
    states is tried by the first live call.
    """
    # A small picture: the ceiling is more than its bytes, so a bill
    # between the body's bytes and the reserved input tokens is no halt.
    transport = CannedTransport(message(ANSWER))
    guard = held(files)
    model = PictureModel(MODEL, guard, transport)
    model.ask(blocks(60))
    small_body = len(transport.bodies[0])
    small = jsonl(files.spend_ledger)[0]["reserved_input_tokens"]
    assert small_body < small
    guard.unlock()

    def settle_with(size: int, billed: int) -> None:
        transport = CannedTransport(message(ANSWER, usage=usage(billed)))
        guard = held(files)
        try:
            PictureModel(MODEL, guard, transport).ask(blocks(size))
        finally:
            guard.unlock()

    # Billed exactly what was reserved, of the three kinds together.
    transport = CannedTransport(message(ANSWER, usage=usage(small - 30, 20, 10)))
    guard = held(files)
    PictureModel(MODEL, guard, transport).ask(blocks(60))
    guard.unlock()
    assert read_ledger(files.spend_ledger).halts() == []

    # A large picture: its bytes are more than its ceiling, so a bill
    # between the reserved input tokens and the body's bytes is a halt.
    transport = CannedTransport(message(ANSWER))
    guard = held(files)
    PictureModel(MODEL, guard, transport).ask(blocks(60_000))
    large_body = len(transport.bodies[0])
    large = jsonl(files.spend_ledger)[-2]["reserved_input_tokens"]
    assert large < large_body
    guard.unlock()
    with pytest.raises(SpendHalted, match=f"{large} input tokens reserved"):
        settle_with(60_000, large + 1)
    (halt,) = read_ledger(files.spend_ledger).halts()
    assert halt.billed_input_tokens == large + 1
    assert halt.reserved_input_tokens == large
    assert halt.reserved_bytes == large_body
    assert halt.input_bound == large

    # No table is read for a line that is settled: with no row at all the
    # ledger reads the same.
    monkeypatch.setattr(prices_module, "IMAGE_TOKENS", {})
    monkeypatch.setattr(prices_module, "PRICES", {})
    assert [one.id for one in read_ledger(files.spend_ledger).halts()] == [halt.id]
    monkeypatch.undo()

    # A halt stops every later call, with a picture or without, until it
    # is cleared.
    with pytest.raises(SpendHalted, match=halt.id):
        held(files)


def test_every_line_of_an_earlier_ledger_reads_as_it_did(files: AgentFiles) -> None:
    """protects=a line written before a request could hold a picture means
    what it meant;
    fails_when=such a line is judged by anything but its reserved bytes;
    no_claim=the lines are written out here, in the shape `main` wrote
    them.
    """

    def earlier(attempt: str, body_bytes: int, billed: int) -> None:
        append_line(
            files.spend_ledger,
            {
                "type": "reserved",
                "attempt": attempt,
                "amount_microusd": body_bytes * 5 + MAX_TOKENS * 20,
                "at": START.isoformat(),
                "model": MODEL,
                "bytes": body_bytes,
                "max_tokens": MAX_TOKENS,
                "for": {"email": "e1"},
            },
        )
        append_line(
            files.spend_ledger,
            {
                "type": "settled",
                "attempt": attempt,
                "cost_microusd": 1_000,
                "input_tokens": billed,
                "output_tokens": 10,
                "cache_read_tokens": 0,
                "cache_write_tokens": 0,
                "reserved_bytes": body_bytes,
                "at": START.isoformat(),
            },
        )

    earlier("a1", 9_000, 9_000)
    earlier("a2", 9_000, 9_001)
    ledger = read_ledger(files.spend_ledger)
    assert [one.id for one in ledger.halts()] == ["a2"]
    one, two = ledger.attempts["a1"], ledger.attempts["a2"]
    assert one.reserved_input_tokens is None and two.reserved_input_tokens is None
    assert (one.input_bound, two.input_bound) == (9_000, 9_000)
    assert ledger.total_micro == 2_000
    with pytest.raises(SpendHalted, match="9001 input tokens for 9000 bytes reserved"):
        held(files)


# --- What is not sent ---------------------------------------------------------------


@pytest.mark.usefixtures("marker_key")
def test_a_body_whose_text_passes_the_limit_is_not_sent(files: AgentFiles) -> None:
    """protects=the largest call with a picture is a number: 200,000 bytes
    of text and one ceiling;
    fails_when=a body one byte over is reserved or sent, a body at the
    limit is not, or the picture's own bytes are counted toward the limit;
    no_claim=a body with no picture has no such limit here.
    """
    assert MAX_TEXT_BYTES == 200_000
    transport = CannedTransport(message(ANSWER, usage=usage(700)))
    model = PictureModel(MODEL, held(files), transport)
    model.ask(blocks(), text="")
    frame = len(transport.bodies[0]) - len(data_of(transport.bodies[0]))

    # Exactly at the limit, with a picture far larger than the room the
    # limit leaves: sent.
    at_limit = "r" * (MAX_TEXT_BYTES - frame)
    parsed = model.ask(blocks(300_000), text=at_limit)
    assert parsed.no_output is None
    body = transport.bodies[1]
    assert len(body) - len(data_of(body)) == MAX_TEXT_BYTES
    assert len(body) > 2 * MAX_TEXT_BYTES

    # One byte more: not reserved and not sent, and the class says so.
    lines = len(jsonl(files.spend_ledger))
    parsed = model.ask(blocks(), text=at_limit + "r")
    assert parsed == Parsed(output=None, no_output="too_large")
    assert len(transport.bodies) == 2
    assert len(jsonl(files.spend_ledger)) == lines

    # A body with no picture is not held to it.
    parsed = model.ask("A day.", text=at_limit + "rrr")
    assert parsed.no_output is None
    assert len(transport.bodies) == 3


@pytest.mark.usefixtures("marker_key")
def test_the_hook_refuses_a_block_it_cannot_count(files: AgentFiles) -> None:
    """protects=nothing is reserved by its bytes that is not billed by its
    bytes;
    fails_when=a body with an image whose source is not base64 text, or
    with a block that is neither a text nor an image, is reserved or sent;
    no_claim=the SDK's own types allow both blocks.
    """
    transport = CannedTransport(message(ANSWER))
    model = PictureModel(MODEL, held(files), transport)
    by_address: Any = {
        "type": "image",
        "source": {"type": "url", "url": "https://example.invalid/home.png"},
    }
    by_file: Any = {"type": "image", "source": {"type": "file", "file_id": "f1"}}
    not_base64: Any = {
        "type": "image",
        "source": {"type": "base64", "media_type": "image/png", "data": "not base64!"},
    }
    empty: Any = {
        "type": "image",
        "source": {"type": "base64", "media_type": "image/png", "data": ""},
    }
    document: Any = {
        "type": "document",
        "source": {"type": "text", "media_type": "text/plain", "data": "A page."},
    }
    for block, said in (
        (by_address, "source is not base64"),
        (by_file, "source is not base64"),
        (not_base64, "source is not base64"),
        (empty, "source is not base64"),
        (document, "neither a text nor an image"),
    ):
        with pytest.raises(PictureRefused, match=said):
            model.ask([block, text_block("A day.")])
    assert transport.requests == []
    assert files.spend_ledger.read_bytes() == b""

    # The count is of the body itself.
    held_body: Json = {
        "system": [{"type": "text", "text": "x"}],
        "messages": [
            {"role": "user", "content": [image_block("image/png", picture(30))]},
            {"role": "assistant", "content": "A text."},
            {"role": "user", "content": [image_block("image/png", picture(60))]},
        ],
    }
    first = len(base64.standard_b64encode(picture(30)))
    second = len(base64.standard_b64encode(picture(60)))
    assert pictures_of(held_body) == (2, first + second)
    with pytest.raises(ValueError, match="image/jpeg"):
        image_block("image/jpeg", picture())


@pytest.mark.usefixtures("marker_key")
def test_a_refused_request_carries_its_status(files: AgentFiles) -> None:
    """protects=the runner can tell a bad request from every other
    refusal;
    fails_when=ModelRejected holds no status, or another than the API's;
    no_claim=what the provider answers for a picture it cannot read.
    """
    for status, kind in ((400, "invalid_request_error"), (401, "authentication_error")):
        transport = CannedTransport(api_error(status, kind))
        guard = held(files)
        with pytest.raises(ModelRejected) as rejected:
            PictureModel(MODEL, guard, transport).ask(blocks())
        guard.unlock()
        assert rejected.value.status == status
        assert rejected.value.reason == f"the API answered {status} ({kind})"
    # Each keeps its reservation as spent.
    assert [line["type"] for line in jsonl(files.spend_ledger)] == [
        "reserved",
        "failed",
        "reserved",
        "failed",
    ]


# --- What a trace keeps -------------------------------------------------------------


@pytest.mark.usefixtures("marker_key")
def test_a_trace_holds_a_pictures_sha256_and_never_its_bytes(
    files: AgentFiles,
) -> None:
    """protects=no picture's bytes are sent to the tracing service;
    fails_when=a kept call or its event holds the picture's base64 text or
    any part of it, or lacks the picture's SHA-256 and the case's id;
    no_claim=nothing is sent here: the tracer keeps what it is handed.
    """
    tracer = StandInTracer()
    transport = CannedTransport(
        message(ANSWER, usage=usage(700)), message(ANSWER, usage=usage(120))
    )
    model = PictureModel(MODEL, held(files), transport, tracer=tracer)
    model.ask(blocks())
    (call,) = tracer.calls
    assert isinstance(call, Call)
    digest = hashlib.sha256(picture()).hexdigest()
    assert call.user == (
        {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/png",
                "sha256": digest,
                "case": "dev-007",
            },
        },
        {"type": "text", "text": "Walked on 2025-03-10."},
    )
    event = event_of(call)
    assert event["input"][-1] == {"role": "user", "content": list(call.user)}
    sent = json.dumps(event)
    data = data_of(transport.bodies[0])
    assert data not in sent and data[:40] not in sent and data[-40:] not in sent
    assert "data" not in event["input"][-1]["content"][0]["source"]
    assert digest in sent

    # A text is kept as it always was.
    model.ask("A day.")
    assert tracer.calls[1].user == "A day."
    assert event_of(tracer.calls[1])["input"][-1] == {
        "role": "user",
        "content": "A day.",
    }
    assert kept_user("A day.", {}) == "A day."
    # A call for no case holds none.
    kept = kept_user(blocks(), {"photograph": "p1"})
    assert not isinstance(kept, str)
    assert kept[0]["source"]["case"] is None
    # A block that is neither is kept nowhere: the call is counted as one
    # that could not be noted.
    odd: Any = [{"type": "document", "source": {}}]
    with pytest.raises(ValueError, match="neither"):
        kept_user(odd, {})
    assert model_module.MAX_TEXT_BYTES == MAX_TEXT_BYTES
    assert SpendGuard(files.spend).image_tokens is None
