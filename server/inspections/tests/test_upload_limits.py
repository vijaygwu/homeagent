"""The limits of the endpoint that takes a file
(docs/specs/m4-7-1-inspections.md, "Where the bytes travel", the bullet on
1,500,000 bytes).

1,500,000 bytes are 2,000,000 characters of base64, and the whole body is
then under the 2,097,152 bytes the server takes. The limit is on the bytes
read and not on a schema: a request that states a longer body is refused
before it is read; one that states no length is read as empty and refused
as not valid; one that sends more than it states is read only as far as it
states, and then fails as JSON; and a body of the largest valid size with
one more name of 200,000 characters is refused before anything is decoded.

The Django test client always states the true length of what it sends. So
each request here is built by hand: `Client.generic` is given no data, and
the WSGI environment it makes is handed its body, the type and the stated
length, or none, as three names of its own (`wsgi.input`, `CONTENT_TYPE`,
`CONTENT_LENGTH`). The body is a stream that counts the bytes the app took
from it, so "before it is read" is read off the stream and not off the
answer. The session's cookie and the CSRF token are the signed-in
client's. Every test is rolled back.
"""

import io
import json
from typing import Any
from uuid import UUID

import pytest

from actions.tests.world import World, table_counts
from audit.models import AuditEntry
from conftest import ApiClient
from inspections.models import InspectionPhotograph
from inspections.tests.reading import UPLOAD, upload_body
from inspections.tests.support import added, png, start_round, system
from tenancy.context import set_company

# What the server takes of a body, in bytes: `DATA_UPLOAD_MAX_MEMORY_SIZE`,
# written out.
SERVER_TAKES = 2_097_152
# The largest file, in bytes, and its text in base64, in characters.
LARGEST_FILE = 1_500_000
LARGEST_TEXT = 2_000_000

HELD = png(tail=b"A made-up file of the world, for the limits of a body. " * 2)


class _Body(io.BytesIO):
    """A request's body as a server hands it to the app: a stream, which
    counts the bytes the app took from it."""

    def __init__(self, content: bytes) -> None:
        super().__init__(content)
        self.taken = 0

    def read(self, size: int | None = -1, /) -> bytes:
        data = super().read(size)
        self.taken += len(data)
        return data

    def readline(self, size: int | None = -1, /) -> bytes:
        data = super().readline(size)
        self.taken += len(data)
        return data


def _send(client: ApiClient, content: bytes, stated: str | None) -> tuple[Any, _Body]:
    """POST `content` to the endpoint as JSON, with the length the request
    states, or with none: the answer, and the stream the app was handed."""
    body = _Body(content)
    environ: dict[str, Any] = {"wsgi.input": body, "CONTENT_TYPE": "application/json"}
    if stated is not None:
        environ["CONTENT_LENGTH"] = stated
    response = client.client.generic(
        "POST", UPLOAD, b"", headers={"X-CSRFToken": client.csrf_token()}, **environ
    )
    return response, body


def _raw(body: dict[str, str]) -> bytes:
    """A body as the bytes of its JSON."""
    return json.dumps(body).encode()


def _padded(body: dict[str, str], length: int) -> bytes:
    """A body as JSON of exactly `length` bytes: the spaces a JSON text
    may hold stand before its last brace."""
    raw = _raw(body)
    assert len(raw) <= length
    padded = raw[:-1] + b" " * (length - len(raw)) + b"}"
    assert len(padded) == length and json.loads(padded) == body
    return padded


def _grown(before: dict[str, int]) -> dict[str, int]:
    """The tables that hold more rows than `before`, each with how many
    more."""
    now = table_counts()
    return {
        table: now[table] - before[table]
        for table in now
        if now[table] != before[table]
    }


def _ground(world: World) -> tuple[UUID, UUID]:
    """A round of March and the fixture's home, which holds `HELD` from
    the system actor in a round of February: the round and the home a
    person can send that file for."""
    unit_id = world.company.unit_ids[0]
    added(system(world), start_round(world, "2025-02-12"), unit_id, HELD)
    return start_round(world, "2025-03-12"), unit_id


@pytest.mark.django_db
def test_a_request_that_states_a_longer_body_than_the_server_takes_is_refused_unread(
    world: World,
) -> None:
    """protects=the limit on a body is on the bytes read: a request that
    states a body over 2,097,152 bytes costs the server nothing, and the
    largest body it takes is taken whole;
    fails_when=a request that states 2,097,153 bytes, with a small valid
    body or with a valid body of that very length, is answered anything
    but 400, has one byte of its body taken, or leaves a row, an audit
    entry among them; or a valid body of exactly 2,097,152 bytes is not
    read whole and carried out;
    no_claim=Django's own reading of a request, through its test client's
    handler: what the server in front of it does with a long body is not
    shown. The 400 is Django's, a page and no command's answer: the spec
    says only that the request is refused before it is read.
    """
    round_id, unit_id = _ground(world)
    client = world.client("manager")
    small = _raw(upload_body("a-key", round_id, unit_id, HELD))
    set_company(world.company.id)
    before = table_counts()

    for name, content in (
        ("a small body that states too much", small),
        ("a body one byte too long", _padded(json.loads(small), SERVER_TAKES + 1)),
    ):
        response, body = _send(client, content, str(SERVER_TAKES + 1))
        assert response.status_code == 400, (name, response.content)
        assert body.taken == 0, name
        assert b"audit_id" not in response.content, name
        set_company(world.company.id)
        assert _grown(before) == {}, name

    # The largest body the server takes, to the byte, is read and carried
    # out.
    whole = _padded(json.loads(small), SERVER_TAKES)
    response, body = _send(client, whole, str(SERVER_TAKES))
    assert response.status_code == 200, response.content
    assert body.taken == SERVER_TAKES
    set_company(world.company.id)
    assert _grown(before) == {
        "inspection_photograph": 1,
        "inspection_photograph_image": 1,
        "command_result": 1,
        "audit_entry": 1,
    }


@pytest.mark.django_db
def test_a_request_that_states_no_length_is_read_as_empty_and_refused_as_not_valid(
    world: World,
) -> None:
    """protects=a body is read only as far as its request states: one
    that states no length is read as empty, and is then a body that is
    not valid, audited as the command's with nothing of it;
    fails_when=a whole, valid body sent with no `CONTENT_LENGTH`, with an
    empty one or with one that is no number is answered anything but 422
    in a command's body; one byte of it is taken; its entry is not one of
    `add_inspection_photograph`, `rejected_invalid`, `validation_error`,
    with the payload `{}` and no key, since nothing was read that could
    hold one; a photograph is stored; or a row beyond the entry is
    written;
    no_claim=Django's own reading of a request. A server that reads a
    body sent in chunks and states its length to the app is not shown.
    """
    round_id, unit_id = _ground(world)
    client = world.client("manager")
    whole = _raw(upload_body("a-key", round_id, unit_id, HELD))

    for stated in (None, "", "many"):
        set_company(world.company.id)
        before = table_counts()

        response, body = _send(client, whole, stated)

        assert response.status_code == 422, (stated, response.content)
        assert body.taken == 0, stated
        answer = response.json()
        assert set(answer) == {"outcome", "error_code", "detail", "audit_id"}
        assert (answer["outcome"], answer["error_code"]) == (
            "rejected_invalid",
            "validation_error",
        ), stated
        set_company(world.company.id)
        assert _grown(before) == {"audit_entry": 1}, stated
        entry = AuditEntry.objects.get(pk=answer["audit_id"])
        assert (
            entry.command_name,
            entry.outcome,
            entry.error_code,
            entry.payload,
            entry.idempotency_key,
            entry.actor_id,
        ) == (
            "add_inspection_photograph",
            "rejected_invalid",
            "validation_error",
            {},
            None,
            world.staff_ids["manager"],
        ), stated
    assert not InspectionPhotograph.objects.filter(round_id=round_id).exists()
    # The same bytes with their true length are a body that is taken.
    response, body = _send(client, whole, str(len(whole)))
    assert response.status_code == 200, response.content
    assert body.taken == len(whole)


@pytest.mark.django_db
def test_a_request_that_sends_more_than_it_states_is_read_only_as_far_as_it_states(
    world: World,
) -> None:
    """protects=the app is handed no byte past the stated length: what a
    request sends beyond it is never read, so a body cannot be longer
    than it says;
    fails_when=a valid body whose request states one byte less, or two
    bytes in all, is answered anything but 400 `Cannot parse request
    body`, has more bytes taken than were stated, or leaves a row, an
    audit entry among them; or a valid body followed by bytes its request
    does not count is not read to the stated length exactly and carried
    out as the body it is;
    no_claim=Django's own reading of a request: the cut that a server
    makes before the app is not shown, only that the app takes no more
    than was stated. A body that fails as JSON is answered by Ninja and
    is no call of the command: nothing is audited, as the spec leaves it.
    """
    round_id, unit_id = _ground(world)
    client = world.client("manager")
    whole = _raw(upload_body("a-key", round_id, unit_id, HELD))
    set_company(world.company.id)
    before = table_counts()

    for stated in (len(whole) - 1, 2):
        response, body = _send(client, whole, str(stated))
        assert response.status_code == 400, (stated, response.content)
        assert response.json() == {"detail": "Cannot parse request body"}, stated
        assert body.taken == stated, stated
        set_company(world.company.id)
        assert _grown(before) == {}, stated

    # A whole body, and after it bytes the request does not count: a name
    # more, which would make the body one that is not valid.
    more = whole + b', "image_copy": "' + b"A" * 1_000 + b'"}'
    response, body = _send(client, more, str(len(whole)))
    assert response.status_code == 200, response.content
    assert body.taken == len(whole)
    set_company(world.company.id)
    assert _grown(before) == {
        "inspection_photograph": 1,
        "inspection_photograph_image": 1,
        "command_result": 1,
        "audit_entry": 1,
    }


@pytest.mark.django_db
def test_the_largest_file_is_taken_and_one_more_name_is_refused_unread(
    world: World,
) -> None:
    """protects=the two limits fit: a file of 1,500,000 bytes, the largest
    a photograph may be, is 2,000,000 characters of base64 in a body the
    server takes, and nothing a body adds to it is decoded or kept;
    fails_when=a PNG of exactly 1,500,000 bytes that the company holds is
    not taken through the endpoint, with its count stored; the body of it
    with one more name of 200,000 characters is answered anything but
    400, has a byte taken, or leaves a row; a text four characters longer
    than 2,000,000 is answered anything but 422 with an entry of the
    command that holds `{}` and the body's key; or the body of the
    largest file is not under 2,097,152 bytes;
    no_claim=one file of the largest size, whose bytes after the header
    are zeros: nothing here decodes a pixel. That the text over the
    schema's length is not decoded is not seen from outside; its entry
    holds nothing of it.
    """
    unit_id = world.company.unit_ids[0]
    largest = png(tail=bytes(LARGEST_FILE - len(png())))
    assert len(largest) == LARGEST_FILE
    added(system(world), start_round(world, "2025-02-12"), unit_id, largest)
    round_id = start_round(world, "2025-03-12")
    client = world.client("manager")
    body = upload_body("the-largest", round_id, unit_id, largest)
    whole = _raw(body)
    assert len(body["image_base64"]) == LARGEST_TEXT
    assert LARGEST_TEXT < len(whole) < SERVER_TAKES
    set_company(world.company.id)
    before = table_counts()

    # One more name of 200,000 characters: over what the server takes.
    with_more = _raw({**body, "idempotency_key": "one-more", "more": "m" * 200_000})
    assert len(with_more) > SERVER_TAKES
    response, stream = _send(client, with_more, str(len(with_more)))
    assert response.status_code == 400, response.content
    assert stream.taken == 0
    set_company(world.company.id)
    assert _grown(before) == {}

    # A text over the schema's length, in a body the server still takes.
    longer = png(tail=bytes(LARGEST_FILE + 3 - len(png())))
    too_long = _raw(upload_body("too-long", round_id, unit_id, longer))
    assert len(json.loads(too_long)["image_base64"]) == LARGEST_TEXT + 4
    assert len(too_long) < SERVER_TAKES
    response, stream = _send(client, too_long, str(len(too_long)))
    assert response.status_code == 422, response.content
    assert stream.taken == len(too_long)
    set_company(world.company.id)
    assert _grown(before) == {"audit_entry": 1}
    entry = AuditEntry.objects.get(pk=response.json()["audit_id"])
    assert (entry.command_name, entry.outcome, entry.error_code) == (
        "add_inspection_photograph",
        "rejected_invalid",
        "validation_error",
    )
    assert (entry.payload, entry.idempotency_key) == ({}, "too-long")

    # The largest file itself is taken.
    response, stream = _send(client, whole, str(len(whole)))
    assert response.status_code == 200, response.content
    assert stream.taken == len(whole)
    assert response.json()["result"] == {
        "photograph_id": response.json()["result"]["photograph_id"],
        "content_type": "image/png",
        "width": 8,
        "height": 6,
    }
    set_company(world.company.id)
    stored = InspectionPhotograph.objects.get(
        pk=response.json()["result"]["photograph_id"]
    )
    assert (stored.round_id, stored.byte_count) == (round_id, LARGEST_FILE)
