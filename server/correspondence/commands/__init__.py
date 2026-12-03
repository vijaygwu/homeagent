"""The commands of owners' emails. Importing this package registers the
four there are: the three a person's work is made of, and the one by
which the system records what the Owner reply agent made of an email."""

from importlib import import_module
from uuid import UUID

from actions.actor import CommandContext
from actions.registry import CommandDenied


def person(ctx: CommandContext) -> UUID:
    """The staff member who finalizes a reply or sets an email aside. Only
    a person does either: the system actor is refused as not allowed, as
    it is where a proposal is decided, and an agent's call never reaches a
    handler, since each of the two commands sets `agent_may_execute` to
    false: an agent may propose one and no more, whatever level is set."""
    if ctx.actor.type != "staff" or ctx.actor.id is None:
        raise CommandDenied
    return ctx.actor.id


# Imported after the helper, which two of the command modules take from
# here.
for _module in (
    "finalize_owner_reply",
    "log_owner_reply_draft",
    "receive_owner_email",
    "set_owner_email_aside",
):
    import_module(f"{__name__}.{_module}")
