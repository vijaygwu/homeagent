"""Cursor encoding for paged lists."""

import base64
import json
from uuid import UUID

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tenancy.api import decode_cursor, encode_cursor

ASSOCIATION_ID = UUID("01960000-0000-7000-8000-0000000000aa")


def _encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def test_cursor_is_unpadded_base64url_of_compact_json() -> None:
    """The cursor is exactly the unpadded base64url of ["name","id"]."""
    cursor = encode_cursor("Baker Condominiums", ASSOCIATION_ID)
    expected = b'["Baker Condominiums","01960000-0000-7000-8000-0000000000aa"]'
    assert cursor == _encode(expected)
    assert "=" not in cursor and "+" not in cursor and "/" not in cursor


@given(name=st.text(), association_id=st.uuids())
def test_cursor_round_trip(name: str, association_id: UUID) -> None:
    """Any name and id survive encode then decode unchanged."""
    assert decode_cursor(encode_cursor(name, association_id)) == (name, association_id)


@pytest.mark.parametrize(
    "cursor",
    [
        "%%%",
        "not base64!",
        _encode(b"not json"),
        _encode(b"\xff\xfe"),
        _encode(json.dumps(["only-one"]).encode()),
        _encode(json.dumps(["a", str(ASSOCIATION_ID), "extra"]).encode()),
        _encode(json.dumps({"name": "a", "id": str(ASSOCIATION_ID)}).encode()),
        _encode(json.dumps([1, str(ASSOCIATION_ID)]).encode()),
        _encode(json.dumps(["a", 7]).encode()),
        _encode(json.dumps(["a", "not-a-uuid"]).encode()),
    ],
)
def test_decode_cursor_rejects_what_it_did_not_make(cursor: str) -> None:
    """Undecodable text and wrong shapes raise ValueError, never anything else."""
    with pytest.raises(ValueError):
        decode_cursor(cursor)
