"""submit_architectural_request: store a request an owner sent in the
portal (docs/specs/m2-3-architectural-requests.md, "The commands").

The system calls it, for the portal's endpoint
(`architectural/submitting.py`). It is a control command and no staff role
holds it, so neither an agent nor a staff member can send in an owner's
name. The text is data: it is stored, and nothing here reads it.
"""

from typing import Annotated
from uuid import UUID

from django.db import models
from pydantic import AfterValidator, BaseModel, Field

from actions.actor import CommandContext
from actions.registry import (
    Command,
    CommandDenied,
    CommandError,
    CommandPayload,
    register,
)
from architectural.commands import lock_login, no_nul
from architectural.models import (
    MAX_REQUEST_LENGTH,
    REQUESTS_A_DAY,
    ArchitecturalRequest,
    Kind,
)
from architectural.status import MAY_BE_FOLLOWED, records_of, request_status
from portal import ownership
from portal.models import PortalUser
from tenancy.models import Unit

# Measured after the white space at the two ends is removed, which
# CommandPayload does for every string.
RequestText = Annotated[
    str, Field(min_length=1, max_length=MAX_REQUEST_LENGTH), AfterValidator(no_nul)
]


class SubmitArchitecturalRequestPayload(CommandPayload):
    portal_user_id: UUID
    unit_id: UUID
    kind: Kind
    text: RequestText
    # The earlier request this one sends again, or null.
    follows_id: UUID | None


class SubmitArchitecturalRequestResult(BaseModel):
    request_id: UUID


@register
class SubmitArchitecturalRequest(Command):
    name = "submit_architectural_request"
    Payload = SubmitArchitecturalRequestPayload
    Result = SubmitArchitecturalRequestResult
    # No staff role: only the system calls it.
    permission_roles = frozenset()
    agent_may_execute = False

    @staticmethod
    def references(
        payload: SubmitArchitecturalRequestPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        named: list[tuple[type[models.Model], UUID]] = [
            (PortalUser, payload.portal_user_id),
            (Unit, payload.unit_id),
        ]
        if payload.follows_id is not None:
            named.append((ArchitecturalRequest, payload.follows_id))
        return named

    @staticmethod
    def association_of(payload: SubmitArchitecturalRequestPayload) -> UUID | None:
        return Unit.objects.values_list("association_id", flat=True).get(
            pk=payload.unit_id
        )

    @staticmethod
    def handle(
        payload: SubmitArchitecturalRequestPayload, ctx: CommandContext
    ) -> SubmitArchitecturalRequestResult:
        if ctx.actor.type != "system":
            raise CommandDenied
        login = lock_login(payload.portal_user_id)
        if not login.is_active:
            raise CommandError("login_disabled")
        if payload.unit_id not in ownership.units_owned_today(login.person_id):
            raise CommandError("not_the_askers_home")
        if payload.follows_id is not None:
            _refuse_unless_it_can_be_followed(payload, payload.follows_id)
        today = ownership.database_date()
        sent = ArchitecturalRequest.objects.filter(
            portal_user_id=login.id, sent_on=today
        )
        if sent.count() >= REQUESTS_A_DAY:
            raise CommandError("too_many_today")
        unit = Unit.objects.get(pk=payload.unit_id)
        request = ArchitecturalRequest.objects.create(
            company_id=ctx.company_id,
            portal_user_id=login.id,
            unit_id=unit.id,
            association_id=unit.association_id,
            kind=payload.kind,
            text=payload.text,
            sent_on=today,
            follows_id=payload.follows_id,
        )
        return SubmitArchitecturalRequestResult(request_id=request.id)


def _refuse_unless_it_can_be_followed(
    payload: SubmitArchitecturalRequestPayload, follows_id: UUID
) -> None:
    """Refuse to follow a request of another login or another home, one that
    is neither denied nor waiting for more information, and one that was
    sent again already. Asked under the lock."""
    earlier = ArchitecturalRequest.objects.get(pk=follows_id)
    if (
        earlier.portal_user_id != payload.portal_user_id
        or earlier.unit_id != payload.unit_id
        or request_status(records_of([follows_id])[follows_id]) not in MAY_BE_FOLLOWED
    ):
        raise CommandError("cannot_be_followed")
    if ArchitecturalRequest.objects.filter(follows_id=follows_id).exists():
        raise CommandError("already_followed")
