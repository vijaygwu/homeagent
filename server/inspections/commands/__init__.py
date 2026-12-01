"""The inspections' commands. Importing this package registers the ten
there are: the seven of inspections by hand, and the three that came with
the agent that reads the photographs
(docs/specs/m4-7-2-photograph-reading.md)."""

from importlib import import_module
from uuid import UUID

from actions.actor import CommandContext
from actions.registry import CommandDenied


def looking_staff_id(ctx: CommandContext) -> UUID:
    """The staff member who marks a photograph as looked at. A look is a
    person's word, stored under that person, so the system actor is
    refused as not allowed: it has no staff user to name, and the table
    cannot hold it. An agent never gets this far: it may propose a look
    and no more, whatever level is set, and a proposal a staff member
    approves runs as that staff member. Written as `recording_staff_id` of
    `signoffs/commands/__init__.py` is."""
    if ctx.actor.type != "staff" or ctx.actor.id is None:
        raise CommandDenied
    return ctx.actor.id


# Imported after the helper, which a command module takes from here.
for _module in (
    "add_inspection_photograph",
    "close_violation",
    "log_closing_proposal",
    "log_photograph_reading",
    "make_violation_notice",
    "record_inspection_finding",
    "record_inspection_rule",
    "record_photograph_looked_at",
    "start_inspection_round",
    "withdraw_inspection_photograph",
):
    import_module(f"{__name__}.{_module}")
