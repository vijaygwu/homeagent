"""set_portal_access: shut a person's access to the owner portal, or open
it again.

Shutting is final for what existed: it ends open sessions, throws the
password away and kills every link made so far, also for a person who was
invited and has not set a password yet. Opening access again restores none
of them: the owner needs a new link.
"""

from uuid import UUID

from django.db import models
from pydantic import BaseModel, StrictBool

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER,
    Command,
    CommandError,
    CommandPayload,
    register,
)
from portal import logins
from portal.commands import staff_member_id
from tenancy.models import Person


class SetPortalAccessPayload(CommandPayload):
    person_id: UUID
    # False shuts the person's access; true opens it again.
    active: StrictBool


class SetPortalAccessResult(BaseModel):
    active: bool


@register
class SetPortalAccess(Command):
    name = "set_portal_access"
    Payload = SetPortalAccessPayload
    Result = SetPortalAccessResult
    permission_roles = ADMIN_MANAGER
    # Who may sign in is a person's decision: an agent may propose a change
    # of access and no more, whatever level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: SetPortalAccessPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Person, payload.person_id)]

    @staticmethod
    def handle(
        payload: SetPortalAccessPayload, ctx: CommandContext
    ) -> SetPortalAccessResult:
        staff_member_id(ctx)
        # An invite, a change of access and the use of a link for one person
        # take turns on the person's row.
        person = logins.lock_person(payload.person_id)
        # Rows change only in portal/logins.py. A call that asks for the
        # state the login is already in changes nothing there.
        found = (
            logins.open_access(person) if payload.active else logins.shut_access(person)
        )
        if not found:
            raise CommandError("no_access")
        return SetPortalAccessResult(active=payload.active)
