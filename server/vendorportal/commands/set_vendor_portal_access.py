"""set_vendor_portal_access: shut a vendor's access to the vendor's portal,
or open it again.

Shutting is final for what existed: it ends open sessions, throws the
password away and kills every link made so far, also for a vendor that was
invited and has not set a password yet. Opening access again restores none
of them: the vendor needs a new link.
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
from tenancy.models import Vendor
from vendorportal import logins
from vendorportal.commands import staff_member_id


class SetVendorPortalAccessPayload(CommandPayload):
    vendor_id: UUID
    # False shuts the vendor's access; true opens it again.
    active: StrictBool


class SetVendorPortalAccessResult(BaseModel):
    active: bool


@register
class SetVendorPortalAccess(Command):
    name = "set_vendor_portal_access"
    Payload = SetVendorPortalAccessPayload
    Result = SetVendorPortalAccessResult
    permission_roles = ADMIN_MANAGER
    # Who may sign in is a person's decision: an agent may propose a change
    # of access and no more, whatever level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: SetVendorPortalAccessPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Vendor, payload.vendor_id)]

    @staticmethod
    def handle(
        payload: SetVendorPortalAccessPayload, ctx: CommandContext
    ) -> SetVendorPortalAccessResult:
        staff_member_id(ctx)
        # An invite, a change of access and the use of a link for one vendor
        # take turns on the vendor's row.
        vendor = logins.lock_vendor(payload.vendor_id)
        # Rows change only in vendorportal/logins.py. A call that asks for
        # the state the login is already in changes nothing there.
        found = (
            logins.open_access(vendor) if payload.active else logins.shut_access(vendor)
        )
        if not found:
            raise CommandError("no_access")
        return SetVendorPortalAccessResult(active=payload.active)
