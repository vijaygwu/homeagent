"""invite_owner: invite a person who owns a unit today to set a password for
the owner portal, or a new one.

The result names the invite and holds no link. A command's result and
payload are both stored, and a link must be stored nowhere: a staff member
takes it afterwards, with a request of its own that is recorded under their
name.
"""

from typing import Literal
from uuid import UUID

from django.db import models
from pydantic import BaseModel

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER,
    Command,
    CommandError,
    CommandPayload,
    register,
)
from audit.api import iso_utc
from portal import logins
from portal.commands import staff_member_id
from portal.models import PortalInvite, PortalUser
from portal.ownership import owns_a_unit_today
from tenancy.models import Person


class InviteOwnerPayload(CommandPayload):
    person_id: UUID


class InviteOwnerResult(BaseModel):
    invite_id: UUID
    # ISO 8601 in UTC with six microsecond digits, as the audit log writes a
    # time: seven days after the invite was made.
    expires_at: str
    # `reset` for a person whose login has a password, which the link will
    # replace; `new` otherwise.
    kind: Literal["new", "reset"]


@register
class InviteOwner(Command):
    name = "invite_owner"
    Payload = InviteOwnerPayload
    Result = InviteOwnerResult
    permission_roles = ADMIN_MANAGER
    # Who may have a login is a person's decision: an agent may propose an
    # invite and no more, whatever level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: InviteOwnerPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Person, payload.person_id)]

    @staticmethod
    def handle(payload: InviteOwnerPayload, ctx: CommandContext) -> InviteOwnerResult:
        staff_id = staff_member_id(ctx)
        # An invite, a change of access and the use of a link for one person
        # take turns on the person's row.
        person = logins.lock_person(payload.person_id)
        # The person's email, trimmed and in lowercase, as the invite and
        # then the login will hold it.
        email = (person.email or "").strip().lower()
        if not email:
            raise CommandError("no_email")
        if not owns_a_unit_today(person.id):
            raise CommandError("not_an_owner")
        login = logins.login_of(person.id)
        if login is not None and not login.is_active:
            raise CommandError("login_disabled")
        # Only this company's logins are looked at, through the fence: an
        # email is one login within a company, and a login at another company
        # is not looked for, is no obstacle and is never told of.
        if PortalUser.objects.filter(email=email).exclude(person_id=person.id).exists():
            raise CommandError("email_in_use")
        # created_at and expires_at are left to the database: one statement,
        # so one reading of its clock.
        invite = PortalInvite.objects.create(
            company_id=ctx.company_id,
            person_id=person.id,
            email=email,
            invited_by_id=staff_id,
        )
        return InviteOwnerResult(
            invite_id=invite.id,
            expires_at=iso_utc(invite.expires_at),
            kind=logins.invite_kind(login),
        )
