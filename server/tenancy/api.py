"""Read endpoints for associations."""

import base64
import binascii
import json
from typing import Literal
from uuid import UUID

from django.db.models import Count, Q
from ninja import Field, Query, Router, Schema
from ninja.errors import ValidationError

from accounts.auth import StaffRequest, StaffSessionAuth
from tenancy.models import Association

router = Router()


class AssociationOut(Schema):
    id: UUID
    name: str
    kind: Literal["hoa", "condo", "townhome"]
    state: str
    unit_count: int


class PageParams(Schema):
    cursor: str | None = None
    limit: int = Field(50, ge=1, le=200)


class AssociationPage(Schema):
    items: list[AssociationOut]
    next_cursor: str | None


def encode_cursor(name: str, association_id: UUID) -> str:
    """The unpadded base64url of the compact JSON array [name, id]."""
    raw = json.dumps([name, str(association_id)], separators=(",", ":"))
    return base64.urlsafe_b64encode(raw.encode()).rstrip(b"=").decode()


def decode_cursor(cursor: str) -> tuple[str, UUID]:
    """Reverse encode_cursor. Raises ValueError for anything it did not make."""
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        value = json.loads(base64.b64decode(padded, altchars=b"-_", validate=True))
    except (binascii.Error, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("cursor does not decode") from exc
    if (
        not isinstance(value, list)
        or len(value) != 2
        or not isinstance(value[0], str)
        or not isinstance(value[1], str)
    ):
        raise ValueError("cursor is not a [name, id] pair")
    return value[0], UUID(value[1])


@router.get("/associations", auth=StaffSessionAuth(), response=AssociationPage)
def list_associations(
    request: StaffRequest, params: Query[PageParams]
) -> dict[str, object]:
    """The company's associations by name then id, one page at a time."""
    associations = Association.objects.annotate(unit_count=Count("unit")).order_by(
        "name", "id"
    )
    if params.cursor:
        try:
            name, association_id = decode_cursor(params.cursor)
        except ValueError as exc:
            raise ValidationError(
                [{"type": "value_error", "loc": ["query", "cursor"], "msg": str(exc)}]
            ) from exc
        associations = associations.filter(
            Q(name__gt=name) | Q(name=name, id__gt=association_id)
        )
    # One row more than asked for: its presence means another page exists.
    rows = list(associations[: params.limit + 1])
    page = rows[: params.limit]
    next_cursor = (
        encode_cursor(page[-1].name, page[-1].id) if len(rows) > params.limit else None
    )
    return {"items": page, "next_cursor": next_cursor}
