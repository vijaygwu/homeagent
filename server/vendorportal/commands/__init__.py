"""The vendor portal's commands. Importing this package registers both of
them."""

from importlib import import_module
from uuid import UUID

from actions.actor import CommandContext
from actions.registry import CommandDenied


def staff_member_id(ctx: CommandContext) -> UUID:
    """The staff member making the call. An invite and a change of access
    are a person's decision, recorded under that person's name, so the
    system actor is refused: it has no staff user to record. An agent never
    gets this far: it may propose either command and no more, and a proposal
    a staff member approves runs as that staff member."""
    if ctx.actor.type != "staff" or ctx.actor.id is None:
        raise CommandDenied
    return ctx.actor.id


# Imported after the helper, which the command modules take from here.
for _module in ("invite_vendor", "set_vendor_portal_access"):
    import_module(f"{__name__}.{_module}")
