"""add_inspection_photograph: add a photograph of one home to a round.

The payload names the photograph's bytes by their SHA-256 and their count
and never holds them: a payload is stored whole in the audit log. The
bytes come beside the call, through `inspections/bytes_beside.py`.

What the file is, is read from its own bytes and from nothing a request
says. A staff member can add only a picture the world drew and the company
already holds, and only on a copy that takes in a photograph from a person
at all: so no photograph of a real place is taken in, by code and not by a
person's care. An agent can never call this command: a proposal cannot
hold bytes."""

import hashlib
from typing import Annotated
from uuid import UUID

from django.db import models
from pydantic import BaseModel, Field

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER,
    Command,
    CommandError,
    CommandPayload,
    register,
)
from inspections import bytes_beside
from inspections.image_header import read_header
from inspections.models import (
    MAX_BYTES,
    MAX_SIDE,
    InspectionPhotograph,
    InspectionPhotographImage,
    InspectionRound,
)
from inspections.rules import is_withdrawn, uploads_off
from ledger.owner import lock_unit
from tenancy.models import Unit

# 64 hexadecimal characters, in lower case.
Sha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class AddInspectionPhotographPayload(CommandPayload):
    round_id: UUID
    unit_id: UUID
    # The SHA-256 of the bytes that come beside the call, and how many
    # there are.
    sha256: Sha256
    byte_count: Annotated[int, Field(strict=True, ge=1, le=MAX_BYTES)]


class AddInspectionPhotographResult(BaseModel):
    photograph_id: UUID
    content_type: str
    width: int
    height: int


@register
class AddInspectionPhotograph(Command):
    name = "add_inspection_photograph"
    Payload = AddInspectionPhotographPayload
    Result = AddInspectionPhotographResult
    permission_roles = ADMIN_MANAGER

    @staticmethod
    def references(
        payload: AddInspectionPhotographPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(InspectionRound, payload.round_id), (Unit, payload.unit_id)]

    @staticmethod
    def association_of(payload: AddInspectionPhotographPayload) -> UUID | None:
        association_id: UUID = InspectionRound.objects.values_list(
            "association_id", flat=True
        ).get(pk=payload.round_id)
        return association_id

    @staticmethod
    def handle(
        payload: AddInspectionPhotographPayload, ctx: CommandContext
    ) -> AddInspectionPhotographResult:
        # The home's lock first: two calls for one home run one after the
        # other, so that the second sees the file the first stored.
        unit = lock_unit(payload.unit_id)
        if uploads_off(ctx.actor):
            raise CommandError("uploads_off")
        content = bytes_beside.current()
        if content is None:
            raise CommandError("bytes_missing")
        if (
            len(content) != payload.byte_count
            or hashlib.sha256(content).hexdigest() != payload.sha256
        ):
            raise CommandError("bytes_differ")
        header = read_header(content)
        if header is None:
            raise CommandError("not_an_image")
        if not (1 <= header.width <= MAX_SIDE and 1 <= header.height <= MAX_SIDE):
            raise CommandError("image_too_large")
        # A person adds only a picture the world drew: one the company
        # holds from the system actor, withdrawn since or not.
        if (
            ctx.actor.type != "system"
            and not InspectionPhotograph.objects.filter(
                sha256=payload.sha256, added_by_type="system"
            ).exists()
        ):
            raise CommandError("not_a_world_picture")
        walked = InspectionRound.objects.get(pk=payload.round_id)
        if unit.association_id != walked.association_id:
            raise CommandError("wrong_association")
        held = InspectionPhotograph.objects.filter(
            round_id=walked.id, unit_id=unit.id, sha256=payload.sha256
        ).values_list("id", flat=True)
        if any(not is_withdrawn(photograph_id) for photograph_id in held):
            raise CommandError("duplicate")
        photograph = InspectionPhotograph.objects.create(
            company_id=ctx.company_id,
            round_id=walked.id,
            unit_id=unit.id,
            sha256=payload.sha256,
            byte_count=payload.byte_count,
            content_type=header.content_type,
            width=header.width,
            height=header.height,
            added_by_type=ctx.actor.type,
            added_by_id=ctx.actor.id,
        )
        InspectionPhotographImage.objects.create(
            company_id=ctx.company_id,
            photograph_id=photograph.id,
            sha256=payload.sha256,
            content=content,
        )
        return AddInspectionPhotographResult(
            photograph_id=photograph.id,
            content_type=header.content_type,
            width=header.width,
            height=header.height,
        )
