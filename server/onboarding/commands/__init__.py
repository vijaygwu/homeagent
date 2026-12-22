"""The commands of an association's rule sheet. Importing this package
registers the three there are: the one by which a person asks for the
documents to be read, the one by which a person records what they say, and
the one by which the system records what the agent made of them."""

from importlib import import_module
from uuid import UUID

from actions.actor import CommandContext
from actions.registry import CommandDenied


def person(ctx: CommandContext) -> UUID:
    """The staff member who asks or records. Only a person does: the system
    actor is refused as not allowed, and an agent's call reaches neither
    handler, since the one is a control command and the other sets
    `agent_may_execute` to false."""
    if ctx.actor.type != "staff" or ctx.actor.id is None:
        raise CommandDenied
    return ctx.actor.id


for _module in (
    "request_sheet_reading",
    "record_association_rules",
    "log_sheet_reading",
):
    import_module(f"{__name__}.{_module}")
