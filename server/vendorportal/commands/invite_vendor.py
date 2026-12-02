"""invite_vendor: invite a vendor to set a password for the vendor's portal,
or a new one.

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
from tenancy.models import Vendor
from vendorportal import logins
from vendorportal.commands import staff_member_id
from vendorportal.models import VendorPortalInvite, VendorPortalUser


class InviteVendorPayload(CommandPayload):
    vendor_id: UUID


class InviteVendorResult(BaseModel):
    invite_id: UUID
    # ISO 8601 in UTC with six microsecond digits, as the audit log writes a
    # time: seven days after the invite was made.
    expires_at: str
    # `reset` for a vendor whose login has a password, which the link will
    # replace; `new` otherwise.
    kind: Literal["new", "reset"]


@register
class InviteVendor(Command):
    name = "invite_vendor"
    Payload = InviteVendorPayload
    Result = InviteVendorResult
    permission_roles = ADMIN_MANAGER
    # Who may have a login is a person's decision: an agent may propose an
    # invite and no more, whatever level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: InviteVendorPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Vendor, payload.vendor_id)]

    @staticmethod
    def handle(payload: InviteVendorPayload, ctx: CommandContext) -> InviteVendorResult:
        staff_id = staff_member_id(ctx)
        # An invite, a change of access and the use of a link for one vendor
        # take turns on the vendor's row.
        vendor = logins.lock_vendor(payload.vendor_id)
        # The vendor's email, trimmed and in lowercase, as the invite and
        # then the login will hold it. Whether the vendor is marked active
        # is not read: a vendor the company has stopped using can be invited.
        email = (vendor.email or "").strip().lower()
        if not email:
            raise CommandError("no_email")
        login = logins.login_of(vendor.id)
        if login is not None and not login.is_active:
            raise CommandError("login_disabled")
        # Only this company's vendor logins are looked at, through the fence:
        # an email is one login within a company. A login at another company
        # and an owner's login with the same address are not looked for, are
        # no obstacle and are never told of.
        if (
            VendorPortalUser.objects.filter(email=email)
            .exclude(vendor_id=vendor.id)
            .exists()
        ):
            raise CommandError("email_in_use")
        # created_at and expires_at are left to the database: one statement,
        # so one reading of its clock.
        invite = VendorPortalInvite.objects.create(
            company_id=ctx.company_id,
            vendor_id=vendor.id,
            email=email,
            invited_by_id=staff_id,
        )
        return InviteVendorResult(
            invite_id=invite.id,
            expires_at=iso_utc(invite.expires_at),
            kind=logins.invite_kind(login),
        )
