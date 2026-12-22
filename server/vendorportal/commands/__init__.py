"""The vendor portal's commands. Importing this package registers the
four there are: the two by which a person decides who may sign in, the one
by which the system sends an invoice for a signed-in vendor, and the one by
which a person returns such an invoice."""

from importlib import import_module
from uuid import UUID

from actions.actor import CommandContext
from actions.registry import CommandDenied
from vendorportal.models import VendorPortalUser


def staff_member_id(ctx: CommandContext) -> UUID:
    """The staff member making the call. An invite and a change of access
    are a person's decision, recorded under that person's name, so the
    system actor is refused: it has no staff user to record. An agent never
    gets this far: it may propose either command and no more, and a proposal
    a staff member approves runs as that staff member."""
    if ctx.actor.type != "staff" or ctx.actor.id is None:
        raise CommandDenied
    return ctx.actor.id


def lock_login(login_id: UUID) -> VendorPortalUser:
    """Lock the login an invoice was sent from, and give it as it then is.

    Both commands of a vendor's submissions take this lock before they read
    what stands, so that two calls about one vendor take turns and the
    second reads what the first left. The submission's own row cannot be
    locked: the app role may not update an append-only table. The lock is
    the no-key kind, which blocks no insert that references the login."""
    return VendorPortalUser.objects.select_for_update(no_key=True).get(pk=login_id)


# Imported after the helpers, which the command modules take from here.
for _module in (
    "invite_vendor",
    "set_vendor_portal_access",
    "submit_vendor_invoice",
    "return_vendor_submission",
):
    import_module(f"{__name__}.{_module}")
